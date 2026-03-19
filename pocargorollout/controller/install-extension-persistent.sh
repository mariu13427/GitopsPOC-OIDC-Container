#!/bin/bash
# =============================================================================
# Script para hacer persistente la extensión Argo Rollouts en ArgoCD
#
# Problema: El JS de la extensión (4.8MB) no cabe en un ConfigMap (3MB limit).
#           La imagen kubectl-argo-rollouts es distroless (no tiene shell).
#           La imagen argocd-extension-installer no se puede descargar (red corp).
#
# Solución: Imagen custom con busybox + JS, usada como init container.
#
# Pasos:
#   1. Construir imagen con busybox + extensions-Rollout.js
#   2. Push a ECR
#   3. Patch argocd-server deployment con init container
# =============================================================================

set -euo pipefail

AWS_ACCOUNT="226633502530"
AWS_REGION="us-east-1"
ECR_REGISTRY="${AWS_ACCOUNT}.dkr.ecr.${AWS_REGION}.amazonaws.com"
IMAGE_NAME="argocd-rollout-extension"
IMAGE_TAG="v0.3.6"
FULL_IMAGE="${ECR_REGISTRY}/${IMAGE_NAME}:${IMAGE_TAG}"
ARGOCD_NS="argocd"

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BUILD_DIR="${SCRIPT_DIR}/extension-init-container"
JS_SOURCE="/tmp/resources/extension-Rollout.js/extensions-Rollout.js"

echo "============================================"
echo " Argo Rollouts Extension - Instalación Persistente"
echo "============================================"
echo ""

# --- Paso 1: Verificar pre-requisitos ---
echo "[1/6] Verificando pre-requisitos..."

if [ ! -f "$JS_SOURCE" ]; then
  echo "⚠️  No se encontró el JS de la extensión en: ${JS_SOURCE}"
  echo "   Descargando desde GitHub..."
  curl -L -o /tmp/extension.tar "https://github.com/argoproj-labs/rollout-extension/releases/download/${IMAGE_TAG}/extension.tar"
  tar -xf /tmp/extension.tar -C /tmp
  if [ ! -f "$JS_SOURCE" ]; then
    echo "❌ No se pudo descargar. Descárgalo manualmente desde otra red:"
    echo "   curl -L -o /tmp/extension.tar https://github.com/argoproj-labs/rollout-extension/releases/download/${IMAGE_TAG}/extension.tar"
    echo "   tar -xf /tmp/extension.tar -C /tmp"
    exit 1
  fi
fi
echo "✅ JS encontrado: $(du -h "$JS_SOURCE" | cut -f1)"

# --- Paso 2: Copiar JS al directorio de build ---
echo "[2/6] Preparando directorio de build..."
cp "$JS_SOURCE" "${BUILD_DIR}/extensions-Rollout.js"

# --- Paso 3: Crear repo ECR si no existe ---
echo "[3/6] Verificando repo ECR..."
aws ecr describe-repositories --repository-names "${IMAGE_NAME}" --region "${AWS_REGION}" --no-verify-ssl 2>/dev/null || \
  aws ecr create-repository --repository-name "${IMAGE_NAME}" --region "${AWS_REGION}" --no-verify-ssl --image-scanning-configuration scanOnPush=false
echo "✅ Repo ECR: ${ECR_REGISTRY}/${IMAGE_NAME}"

# --- Paso 4: Build y push ---
echo "[4/6] Login a ECR..."
aws ecr get-login-password --region "${AWS_REGION}" --no-verify-ssl | docker login --username AWS --password-stdin "${ECR_REGISTRY}"

echo "[5/6] Build y push de imagen..."
docker build --platform linux/amd64 -t "${FULL_IMAGE}" "${BUILD_DIR}"
docker push "${FULL_IMAGE}"
echo "✅ Imagen: ${FULL_IMAGE}"

# Cleanup JS del directorio de build
rm -f "${BUILD_DIR}/extensions-Rollout.js"

# --- Paso 5: Patch argocd-server ---
echo "[6/6] Aplicando patch al argocd-server..."

# Usar patch inline porque el JSON patch con "add" a arrays puede fallar
# si initContainers no existe. Usamos strategic merge patch en su lugar.
kubectl -n "${ARGOCD_NS}" patch deployment argocd-server --type strategic -p "
spec:
  template:
    spec:
      initContainers:
      - name: rollout-extension
        image: ${FULL_IMAGE}
        command: [\"cp\", \"/extension/extensions-Rollout.js\", \"/tmp/extensions/\"]
        volumeMounts:
        - name: rollout-extension
          mountPath: /tmp/extensions
      volumes:
      - name: rollout-extension
        emptyDir: {}
"

# Agregar volumeMount al container principal (argocd-server)
# El argocd-server busca extensiones en /tmp/extensions/ui/<extension-name>/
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
echo "============================================"
echo " ✅ Instalación completada"
echo "============================================"
echo ""
echo "Esperando a que el nuevo pod arranque..."
kubectl -n "${ARGOCD_NS}" rollout status deployment/argocd-server --timeout=120s

echo ""
echo "Verificando extensión en el pod..."
POD=$(kubectl -n "${ARGOCD_NS}" get pods -l app.kubernetes.io/name=argocd-server -o jsonpath='{.items[0].metadata.name}')
kubectl -n "${ARGOCD_NS}" exec "${POD}" -- ls -la /tmp/extensions/ui/extension-Rollout.js/

echo ""
echo "✅ La extensión Argo Rollouts es ahora persistente."
echo "   Si el pod se reinicia, el init container copiará el JS automáticamente."
echo ""
echo "Para verificar en ArgoCD UI:"
echo "  kubectl -n argocd port-forward svc/argocd-server 8084:443"
echo "  Abrir: https://localhost:8084"
echo "  Navegar a la app canary-demo → pestaña 'Rollout'"
