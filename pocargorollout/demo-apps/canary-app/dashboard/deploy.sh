#!/bin/bash
set -e

# Deploy script for canary dashboard

NAMESPACE="canary-demo"

echo "Deploying Canary Dashboard to ${NAMESPACE}..."

# Apply RBAC
echo "Applying ServiceAccount and RBAC..."
kubectl apply -f k8s/serviceaccount.yaml

# Apply Service
echo "Applying Service..."
kubectl apply -f k8s/service.yaml

# Apply Deployment
echo "Applying Deployment..."
kubectl apply -f k8s/deployment.yaml

# Apply Ingress (optional)
if [ "$DEPLOY_INGRESS" = "true" ]; then
    echo "Applying Ingress..."
    kubectl apply -f k8s/ingress.yaml
fi

echo "Waiting for deployment to be ready..."
kubectl rollout status deployment/canary-dashboard -n ${NAMESPACE} --timeout=120s

echo "Deployment complete!"
echo ""
echo "Access the dashboard:"
echo "  kubectl port-forward -n ${NAMESPACE} svc/canary-dashboard 8501:80"
echo "  Open http://localhost:8501 in your browser"
echo ""
echo "Or with ingress:"
echo "  Add '127.0.0.1 canary-dashboard.local' to /etc/hosts"
echo "  Open http://canary-dashboard.local in your browser"
