#!/bin/bash
set -e

# Deploy script for canary demo application

NAMESPACE="canary-demo"

echo "Deploying Canary Demo Application to ${NAMESPACE}..."

# Create namespace if it doesn't exist
kubectl apply -f k8s/namespace.yaml

# Apply base Kubernetes manifests
echo "Applying ConfigMap..."
kubectl apply -f k8s/configmap.yaml

echo "Applying Service..."
kubectl apply -f k8s/service.yaml

echo "Applying Deployment..."
kubectl apply -f k8s/deployment.yaml

# Apply ServiceMonitor if Prometheus Operator is installed
if kubectl get crd servicemonitors.monitoring.coreos.com &> /dev/null; then
    echo "Applying ServiceMonitor..."
    kubectl apply -f k8s/servicemonitor.yaml
else
    echo "Skipping ServiceMonitor (Prometheus Operator not installed)"
fi

echo "Waiting for deployment to be ready..."
kubectl rollout status deployment/canary-demo -n ${NAMESPACE} --timeout=120s

echo "Deployment complete!"
echo ""
echo "Check status:"
echo "  kubectl get pods -n ${NAMESPACE}"
echo "  kubectl logs -n ${NAMESPACE} -l app=canary-demo"
echo ""
echo "Access the application:"
echo "  kubectl port-forward -n ${NAMESPACE} svc/canary-demo 8080:80"
echo "  curl http://localhost:8080"
