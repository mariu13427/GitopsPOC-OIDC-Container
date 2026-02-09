#!/bin/bash
set -e

# Deploy script for canary demo application with Argo Rollouts

NAMESPACE="canary-demo"

echo "Deploying Canary Demo Application with Argo Rollouts to ${NAMESPACE}..."

# Create namespace if it doesn't exist
echo "Creating namespace..."
kubectl apply -f k8s/namespace.yaml

# Apply base Kubernetes manifests
echo "Applying ConfigMap..."
kubectl apply -f k8s/configmap.yaml

echo "Applying Service..."
kubectl apply -f k8s/service.yaml

# Apply ServiceMonitor if Prometheus Operator is installed
if kubectl get crd servicemonitors.monitoring.coreos.com &> /dev/null; then
    echo "Applying ServiceMonitor..."
    kubectl apply -f k8s/servicemonitor.yaml
else
    echo "Skipping ServiceMonitor (Prometheus Operator not installed)"
fi

# Apply Analysis Templates
echo "Applying Analysis Templates..."
kubectl apply -f analysis/success-rate.yaml
kubectl apply -f analysis/latency.yaml

# Apply Istio configurations
echo "Applying Istio configurations..."
kubectl apply -f istio/destinationrule.yaml
kubectl apply -f istio/virtualservice.yaml

# Apply Rollout (replaces Deployment)
echo "Applying Rollout..."
kubectl apply -f k8s/rollout.yaml

echo "Waiting for rollout to be ready..."
kubectl argo rollouts status canary-demo -n ${NAMESPACE} --timeout=120s || true

echo "Deployment complete!"
echo ""
echo "Check rollout status:"
echo "  kubectl argo rollouts get rollout canary-demo -n ${NAMESPACE}"
echo "  kubectl argo rollouts status canary-demo -n ${NAMESPACE}"
echo ""
echo "Watch rollout progress:"
echo "  kubectl argo rollouts get rollout canary-demo -n ${NAMESPACE} --watch"
echo ""
echo "Check pods:"
echo "  kubectl get pods -n ${NAMESPACE}"
echo ""
echo "Access the application:"
echo "  kubectl port-forward -n ${NAMESPACE} svc/canary-demo 8080:80"
echo "  curl http://localhost:8080"
echo ""
echo "Promote canary manually:"
echo "  kubectl argo rollouts promote canary-demo -n ${NAMESPACE}"
echo ""
echo "Abort rollout:"
echo "  kubectl argo rollouts abort canary-demo -n ${NAMESPACE}"
