#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
USER_NAME="${DOCKERHUB_USER:-matinghanbari}"
TAG="${IMAGE_TAG:-latest}"
IMAGE="${USER_NAME}/ds-a3-bank:${TAG}"
echo "Building $IMAGE"
docker build -t "$IMAGE" -t "matinghanbari/ds-a3-bank:${TAG}" .
if [[ "${PUSH:-1}" == "1" ]]; then
  echo "Pushing $IMAGE"
  docker push "$IMAGE"
  if [[ "$USER_NAME" != "matinghanbari" ]]; then
    docker push "matinghanbari/ds-a3-bank:${TAG}" || true
  fi
fi
echo "OK $IMAGE"
