#!/usr/bin/env bash
# Bring up Minikube with NetworkPolicy (calico), Ingress, metrics-server, and CloudNativePG.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PROFILE="${MINIKUBE_PROFILE:-dsbank}"
CPUS="${MINIKUBE_CPUS:-4}"
MEMORY="${MINIKUBE_MEMORY:-8192}"
DRIVER="${MINIKUBE_DRIVER:-docker}"
CNPG_VERSION="${CNPG_VERSION:-1.25.1}"
IMAGE="${DOCKERHUB_USER:-matinghanbari}/ds-a3-bank:${IMAGE_TAG:-latest}"

echo "==> minikube start (profile=$PROFILE, cni=calico)"
if ! minikube status -p "$PROFILE" >/dev/null 2>&1; then
  minikube start -p "$PROFILE" --driver="$DRIVER" --cpus="$CPUS" --memory="$MEMORY" --cni=calico
else
  echo "    already running"
fi
kubectl config use-context "$PROFILE" >/dev/null || kubectl config use-context "minikube"

echo "==> addons: ingress + metrics-server"
minikube addons enable ingress -p "$PROFILE"
minikube addons enable metrics-server -p "$PROFILE"

echo "==> CloudNativePG operator $CNPG_VERSION"
kubectl apply --server-side -f \
  "https://raw.githubusercontent.com/cloudnative-pg/cloudnative-pg/release-${CNPG_VERSION%.*}/releases/cnpg-${CNPG_VERSION}.yaml"
kubectl wait --for=condition=Available deployment/cnpg-controller-manager -n cnpg-system --timeout=180s

echo "==> build + load image into minikube: $IMAGE"
eval "$(minikube -p "$PROFILE" docker-env)"
docker build -t "$IMAGE" .
# Also tag the plain name used in manifests
docker tag "$IMAGE" "matinghanbari/ds-a3-bank:${IMAGE_TAG:-latest}"

echo "==> apply manifests"
kubectl apply -k k8s/

echo "==> wait for CNPG clusters"
for c in meta pg-a pg-b; do
  echo "    waiting for cluster/$c"
  kubectl -n dsbank wait --for=condition=Ready cluster/"$c" --timeout=600s
done

echo "==> wait for app deployments"
for d in bank-a bank-b coordinator gateway; do
  kubectl -n dsbank rollout status deploy/"$d" --timeout=300s
done

IP="$(minikube -p "$PROFILE" ip)"
echo
echo "Ready."
echo "  Gateway NodePort:  http://${IP}:30080"
echo "  Coordinator admin: http://${IP}:30090"
echo "  Ingress host:      http://bank.local  (add '${IP} bank.local' to /etc/hosts)"
echo "  export BANK_GATEWAY=http://${IP}:30080"
echo "  export COORD_ADMIN=http://${IP}:30090"
