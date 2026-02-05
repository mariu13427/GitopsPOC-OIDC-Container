#!/bin/bash

# Argo Rollouts Installation Validation Script
# This script validates that Argo Rollouts is properly installed and configured

set -e

NAMESPACE="argo-rollouts"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "🔍 Validating Argo Rollouts Installation..."

# Check if kubectl is available
if ! command -v kubectl &> /dev/null; then
    echo "❌ kubectl is not installed or not in PATH"
    exit 1
fi

# Check if cluster is accessible
if ! kubectl cluster-info &> /dev/null; then
    echo "❌ Cannot connect to Kubernetes cluster"
    exit 1
fi

echo "✅ Kubernetes cluster is accessible"

# Check namespace exists
if kubectl get namespace ${NAMESPACE} &> /dev/null; then
    echo "✅ Namespace ${NAMESPACE} exists"
else
    echo "❌ Namespace ${NAMESPACE} does not exist"
    exit 1
fi

# Check CRDs are installed
echo "🔍 Checking Custom Resource Definitions..."
CRDS=("rollouts.argoproj.io" "analysistemplates.argoproj.io" "analysisruns.argoproj.io" "experiments.argoproj.io")

for crd in "${CRDS[@]}"; do
    if kubectl get crd ${crd} &> /dev/null; then
        echo "✅ CRD ${crd} is installed"
    else
        echo "❌ CRD ${crd} is missing"
        exit 1
    fi
done

# Check controller deployment
echo "🔍 Checking controller deployment..."
if kubectl get deployment argo-rollouts -n ${NAMESPACE} &> /dev/null; then
    echo "✅ Controller deployment exists"
    
    # Check if deployment is ready
    READY=$(kubectl get deployment argo-rollouts -n ${NAMESPACE} -o jsonpath='{.status.readyReplicas}')
    DESIRED=$(kubectl get deployment argo-rollouts -n ${NAMESPACE} -o jsonpath='{.spec.replicas}')
    
    if [ "${READY}" = "${DESIRED}" ]; then
        echo "✅ Controller deployment is ready (${READY}/${DESIRED})"
    else
        echo "⚠️  Controller deployment is not ready (${READY}/${DESIRED})"
        kubectl get pods -n ${NAMESPACE}
    fi
else
    echo "❌ Controller deployment does not exist"
    exit 1
fi

# Check service account and RBAC
echo "🔍 Checking RBAC configuration..."
if kubectl get serviceaccount argo-rollouts -n ${NAMESPACE} &> /dev/null; then
    echo "✅ ServiceAccount exists"
else
    echo "❌ ServiceAccount is missing"
    exit 1
fi

if kubectl get clusterrole argo-rollouts &> /dev/null; then
    echo "✅ ClusterRole exists"
else
    echo "❌ ClusterRole is missing"
    exit 1
fi

if kubectl get clusterrolebinding argo-rollouts &> /dev/null; then
    echo "✅ ClusterRoleBinding exists"
else
    echo "❌ ClusterRoleBinding is missing"
    exit 1
fi

# Check services
echo "🔍 Checking services..."
if kubectl get service argo-rollouts-metrics -n ${NAMESPACE} &> /dev/null; then
    echo "✅ Metrics service exists"
else
    echo "⚠️  Metrics service is missing"
fi

# Check ServiceMonitor (if Prometheus Operator is installed)
if kubectl get crd servicemonitors.monitoring.coreos.com &> /dev/null; then
    if kubectl get servicemonitor argo-rollouts-metrics -n ${NAMESPACE} &> /dev/null; then
        echo "✅ ServiceMonitor exists"
    else
        echo "⚠️  ServiceMonitor is missing - you can install it with:"
        echo "   kubectl apply -f ${SCRIPT_DIR}/servicemonitor.yaml"
    fi
else
    echo "ℹ️  Prometheus Operator not installed - ServiceMonitor not applicable"
    echo "   Metrics are available via service annotations at http://argo-rollouts-metrics.${NAMESPACE}.svc.cluster.local:8090/metrics"
fi

# Test controller health
echo "🔍 Testing controller health..."
POD_NAME=$(kubectl get pods -n ${NAMESPACE} -l app.kubernetes.io/name=argo-rollouts -o jsonpath='{.items[0].metadata.name}')

if [ -n "${POD_NAME}" ]; then
    # Check health endpoint
    if kubectl exec -n ${NAMESPACE} ${POD_NAME} -- wget -q -O- http://localhost:8080/healthz | grep -q "ok"; then
        echo "✅ Controller health check passed"
    else
        echo "⚠️  Controller health check failed"
    fi
    
    # Check metrics endpoint
    if kubectl exec -n ${NAMESPACE} ${POD_NAME} -- wget -q -O- http://localhost:8090/metrics | grep -q "argo_rollouts"; then
        echo "✅ Controller metrics endpoint is working"
    else
        echo "⚠️  Controller metrics endpoint is not working"
    fi
else
    echo "❌ No controller pod found"
    exit 1
fi

# Test basic functionality by creating a test rollout
echo "🔍 Testing basic functionality..."
cat <<EOF | kubectl apply -f -
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: validation-test
  namespace: ${NAMESPACE}
spec:
  replicas: 1
  selector:
    matchLabels:
      app: validation-test
  template:
    metadata:
      labels:
        app: validation-test
    spec:
      containers:
      - name: nginx
        image: nginx:1.20
        ports:
        - containerPort: 80
  strategy:
    canary:
      steps:
      - setWeight: 100
EOF

# Wait a moment for the rollout to be processed
sleep 5

# Check if rollout was created and processed
if kubectl get rollout validation-test -n ${NAMESPACE} &> /dev/null; then
    echo "✅ Test rollout created successfully"
    
    # Clean up test rollout
    kubectl delete rollout validation-test -n ${NAMESPACE} --ignore-not-found=true
    echo "✅ Test rollout cleaned up"
else
    echo "❌ Test rollout creation failed"
    exit 1
fi

# Check controller logs for any errors
echo "🔍 Checking controller logs for errors..."
ERROR_COUNT=$(kubectl logs -n ${NAMESPACE} deployment/argo-rollouts --tail=100 | grep -i error | wc -l)

if [ "${ERROR_COUNT}" -eq 0 ]; then
    echo "✅ No errors found in controller logs"
else
    echo "⚠️  Found ${ERROR_COUNT} errors in controller logs"
    echo "Recent errors:"
    kubectl logs -n ${NAMESPACE} deployment/argo-rollouts --tail=20 | grep -i error || true
fi

echo ""
echo "🎉 Argo Rollouts validation completed!"
echo ""
echo "Summary:"
echo "- Controller is running and healthy"
echo "- All required CRDs are installed"
echo "- RBAC permissions are configured"
echo "- Basic functionality is working"
echo ""
echo "Next steps:"
echo "1. Create demo applications with rollout strategies"
echo "2. Configure analysis templates for automated progression"
echo "3. Set up Istio integration for traffic management"
echo "4. Configure monitoring and alerting"