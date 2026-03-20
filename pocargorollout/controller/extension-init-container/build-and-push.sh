#!/bin/bash
# Script para construir y pushear la imagen del init container
# que contiene el JS de la extensión Argo Rollouts para ArgoCD
#
# Pre-requisitos:
#   - El archivo extensions-Rollout.js debe estar en /tmp/resources/extension-Rollout.js/
#   - AWS CLI configurado con acceso a ECR
#   - Docker (Colima) corriendo

set -euo pipefail

AWS_ACCOUNT="226633502530"
AWS_REGION="us-east-1"
ECR_REGISTRY="${AWS_ACCOUNT}.dkr.ecr.${AWS_REGION}.amazonaws.com"
IMAGE_NAME="argocd-rollout-extension"
IMAGE_TAG="v0.3.6"
FULL_IMAGE="${ECR_REGISTRY}/${IMAGE_NAME}:${IMAGE_TAG}"

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
JS_SOURCE="/tmp/resources/extension-Rollout.js/extensions-Rollout.js"

echo "=== Build Init Container: Argo Rollouts Extension ==="

# 1. Verificar que el JS existe
if [ ! -f "$JS_SOURCE" ]; then
  echo "ERROR: No se encontró ${JS_SOURCE}"
  echo "Descárgalo primero:"
  echo "  curl -L -o /tmp/extension.tar https://github.com/argoproj-labs/rollout-extension/releases/download/v0.3.6/extension.tar"
  echo "  tar -xf /tmp/extension.tar -C /tmp"
  exit 1
fi

# 2. Copiar JS al directorio de build
cp "$JS_SOURCE" "${SCRIPT_DIR}/extensions-Rollout.js"
echo "✅ JS copiado al directorio de build ($(du -h "${SCRIPT_DIR}/extensions-Rollout.js" | cut -f1))"

# 3. Crear repo ECR si no existe
echo "Creando repo ECR ${IMAGE_NAME} (si no existe)..."
aws ecr describe-repositories --repository-names "${IMAGE_NAME}" --region "${AWS_REGION}" 2>/dev/null || \
  aws ecr create-repository --repository-name "${IMAGE_NAME}" --region "${AWS_REGION}" --image-scanning-configuration scanOnPush=false

# 4. Login a ECR
echo "Login a ECR..."
aws ecr get-login-password --region "${AWS_REGION}" | docker login --username AWS --password-stdin "${ECR_REGISTRY}"

# 5. Build (linux/amd64 para EKS)
echo "Building ${FULL_IMAGE}..."
docker build --platform linux/amd64 -t "${FULL_IMAGE}" "${SCRIPT_DIR}"

# 6. Push
echo "Pushing ${FULL_IMAGE}..."
docker push "${FULL_IMAGE}"

# 7. Cleanup
rm -f "${SCRIPT_DIR}/extensions-Rollout.js"

echo ""
echo "✅ Imagen pusheada: ${FULL_IMAGE}"
echo ""
echo "Siguiente paso: aplicar el patch al argocd-server:"
echo "  kubectl -n argocd patch deployment argocd-server --type json -p '\$(cat ${SCRIPT_DIR}/../argocd-server-extension-patch.json)'"
