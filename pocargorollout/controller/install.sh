#!/bin/bash

# Argo Rollouts Controller Installation Script
# This script installs the Argo Rollouts controller in an EKS cluster

set -e

NAMESPACE="argo-rollouts"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "🚀 Installing Argo Rollouts Controller..."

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

# Install CRDs first
echo "📦 Installing Custom Resource Definitions..."
kubectl apply -f "${SCRIPT_DIR}/crds.yaml"

# Create namespace
echo "📦 Creating namespace: ${NAMESPACE}"
kubectl apply -f "${SCRIPT_DIR}/namespace.yaml"

# Install RBAC
echo "🔐 Installing RBAC permissions..."
kubectl apply -f "${SCRIPT_DIR}/rbac.yaml"

# Install controller
echo "🎛️  Installing Argo Rollouts controller..."
kubectl apply -f "${SCRIPT_DIR}/controller.yaml"

# Install service and monitoring
echo "📊 Installing service and monitoring..."
kubectl apply -f "${SCRIPT_DIR}/service.yaml"

# Check if ServiceMonitor CRD exists and install if available
if kubectl get crd servicemonitors.monitoring.coreos.com &> /dev/null; then
    echo "📊 Installing ServiceMonitor for Prometheus integration..."
    kubectl apply -f "${SCRIPT_DIR}/servicemonitor.yaml"
    echo "✅ ServiceMonitor installed successfully"
else
    echo "ℹ️  Prometheus Operator not detected - ServiceMonitor skipped"
    echo "   Metrics are still available via service annotations for manual Prometheus configuration"
fi

# Wait for controller to be ready
echo "⏳ Waiting for controller to be ready..."
kubectl wait --for=condition=available --timeout=300s deployment/argo-rollouts -n ${NAMESPACE}

# Verify installation
echo "🔍 Verifying installation..."
kubectl get pods -n ${NAMESPACE}
kubectl get services -n ${NAMESPACE}

# Check if ServiceMonitor CRD exists (for Prometheus integration)
if kubectl get crd servicemonitors.monitoring.coreos.com &> /dev/null; then
    echo "✅ ServiceMonitor CRD found - Prometheus integration available"
else
    echo "⚠️  ServiceMonitor CRD not found - Prometheus integration not available"
    echo "   Install Prometheus Operator to enable metrics collection"
fi

echo ""
echo "🎉 Argo Rollouts Controller installation completed!"
echo ""
echo "Next steps:"
echo "1. Verify the installation: kubectl get pods -n ${NAMESPACE}"
echo "2. Check controller logs: kubectl logs -n ${NAMESPACE} deployment/argo-rollouts"
echo "3. Install kubectl argo rollouts plugin for CLI management:"
echo "   curl -LO https://github.com/argoproj/argo-rollouts/releases/latest/download/kubectl-argo-rollouts-linux-amd64"
echo "   chmod +x ./kubectl-argo-rollouts-linux-amd64"
echo "   sudo mv ./kubectl-argo-rollouts-linux-amd64 /usr/local/bin/kubectl-argo-rollouts"
echo ""
echo "Documentation: https://argo-rollouts.readthedocs.io/"