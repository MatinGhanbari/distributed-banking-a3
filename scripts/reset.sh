#!/usr/bin/env bash
# Tear down and re-apply the dsbank namespace (keeps the CNPG operator).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
NS="${NS:-dsbank}"
echo "Deleting namespace $NS (if present)"
kubectl delete ns "$NS" --wait=true --timeout=300s 2>/dev/null || true
echo "Re-applying"
kubectl apply -k k8s/
for c in meta pg-a pg-b; do
  kubectl -n "$NS" wait --for=condition=Ready "cluster/$c" --timeout=600s
done
for d in bank-a bank-b coordinator gateway; do
  kubectl -n "$NS" rollout status "deploy/$d" --timeout=300s
done
echo "reset complete"
