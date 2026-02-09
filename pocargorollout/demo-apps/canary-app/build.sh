#!/bin/bash
set -e

# Build script for canary demo application

VERSION=${1:-v1.0.0}
REGISTRY=${REGISTRY:-""}
IMAGE_NAME="canary-demo"

if [ -n "$REGISTRY" ]; then
    FULL_IMAGE="${REGISTRY}/${IMAGE_NAME}:${VERSION}"
else
    FULL_IMAGE="${IMAGE_NAME}:${VERSION}"
fi

echo "Building ${FULL_IMAGE}..."

# Build Docker image
docker build -t "${FULL_IMAGE}" .

echo "Successfully built ${FULL_IMAGE}"

# Optionally push to registry
if [ "$PUSH" = "true" ] && [ -n "$REGISTRY" ]; then
    echo "Pushing ${FULL_IMAGE}..."
    docker push "${FULL_IMAGE}"
    echo "Successfully pushed ${FULL_IMAGE}"
fi

echo "Done!"
