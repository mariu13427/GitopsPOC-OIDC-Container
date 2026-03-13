#!/bin/bash
set -e

# Build script for canary dashboard

VERSION=${1:-latest}
REGISTRY=${REGISTRY:-""}
IMAGE_NAME="canary-dashboard"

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
