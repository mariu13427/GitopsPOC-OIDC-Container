#!/bin/bash

# Quick fix script for service configuration
# This script applies the corrected service.yaml without ServiceMonitor

set -e

NAMESPACE="argo-rollouts"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "🔧 Applying corrected service configuration..."

# Apply the corrected service configuration
kubectl apply -f "${SCRIPT_DIR}/service.yaml"

echo "✅ Service configuration applied successfully"

# Check if Prometheus Operator is available for optional ServiceMonitor
if kubectl get crd servicemonitors.monitoring.coreos.com &> /dev/null; then
    echo "📊 Prometheus Operator detected - you can optionally install ServiceMonitor:"
    echo "   kubectl apply -f ${SCRIPT_DIR}/servicemonitor.yaml"
else
    echo "ℹ️  Prometheus Operator not detected"
    echo "   Metrics are available via service annotations for manual Prometheus configuration"
    echo "   Service endpoint: http://argo-rollouts-metrics.${NAMESPACE}.svc.cluster.local:8090/metrics"
fi

echo ""
echo "🎉 Service configuration fix completed!"