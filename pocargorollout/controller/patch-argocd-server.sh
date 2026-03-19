#!/bin/bash
# =============================================================================
# Patch argocd-server con init container para extensión Argo Rollouts
# Ejecutar después de que la imagen esté en ECR (via GitHub Actions)
# =============================================================================

set -euo pipefail

ECR_IMAGE="226633502530.dkr.ecr.us-east-1.amazonaws.com/argocd-rollout-extension:v0.3.6"
ARGOCD_NS="argocd"

echo "=== Patch ArgoCD Server: Rollout Extension ==="

# Strategic merge patch: agrega init container + volume
kubectl -n "${ARGOCD_NS}" patch deployment argocd-server --type strategic -p "
spec:
  template:
    spec:
      initContainers:
      - name: rollout-extension
        image: ${ECR_IMAGE}
        command: [\"cp\", \"/extension/extensions-Rollout.js\", \"/tmp/extensions/\"]
        volumeMounts:
        - name: rollout-extension
          mountPath: /tmp/extensions
      volumes:
      - name: rollout-extension
        emptyDir: {}
"

# JSON patch: agrega volumeMount al container argocd-server
kubectl -n "${ARGOCD_NS}" patch deployment argocd-server --type json -p '[
  {
    "op": "add",
    "path": "/spec/template/spec/containers/0/volumeMounts/-",
    "value": {
      "name": "rollout-extension",
      "mountPath": "/tmp/extensions/ui/extension-Rollout.js"
    }
  }
]'

echo ""
echo "Esperando rollout del nuevo pod..."
kubectl -n "${ARGOCD_NS}" rollout status deployment/argocd-server --timeout=120s

echo ""
echo "Verificando extensión..."
POD=$(kubectl -n "${ARGOCD_NS}" get pods -l app.kubernetes.io/name=argocd-server -o jsonpath='{.items[0].metadata.name}')
kubectl -n "${ARGOCD_NS}" exec "${POD}" -- ls -la /tmp/extensions/ui/extension-Rollout.js/

echo ""
echo "✅ Extensión persistente instalada."
echo "   kubectl -n argocd port-forward svc/argocd-server 8084:443"
