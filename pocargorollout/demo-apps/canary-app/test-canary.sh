#!/bin/bash
set -e

# Test script for canary deployment

NAMESPACE="canary-demo"
NEW_VERSION=${1:-v2.0.0}

echo "Testing Canary Deployment with version ${NEW_VERSION}..."

# Update the rollout with new version
echo "Updating rollout to version ${NEW_VERSION}..."
kubectl set image rollout/canary-demo \
  canary-demo=canary-demo:${NEW_VERSION} \
  -n ${NAMESPACE}

echo ""
echo "Rollout updated! Watching progress..."
echo ""

# Watch the rollout progress
kubectl argo rollouts get rollout canary-demo -n ${NAMESPACE} --watch &
WATCH_PID=$!

# Wait a bit for the rollout to start
sleep 5

echo ""
echo "=== Rollout Commands ==="
echo ""
echo "Promote to next step:"
echo "  kubectl argo rollouts promote canary-demo -n ${NAMESPACE}"
echo ""
echo "Skip all steps and promote immediately:"
echo "  kubectl argo rollouts promote canary-demo -n ${NAMESPACE} --full"
echo ""
echo "Abort the rollout:"
echo "  kubectl argo rollouts abort canary-demo -n ${NAMESPACE}"
echo ""
echo "Retry a failed rollout:"
echo "  kubectl argo rollouts retry rollout canary-demo -n ${NAMESPACE}"
echo ""
echo "Check analysis runs:"
echo "  kubectl get analysisrun -n ${NAMESPACE}"
echo ""
echo "View traffic split:"
echo "  kubectl get virtualservice canary-demo-vsvc -n ${NAMESPACE} -o yaml"
echo ""

# Keep the watch running
wait $WATCH_PID
