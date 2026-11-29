#!/usr/bin/env bash
# Demonstrate rolling update + rollback under the live cluster (used by exp6 / demo video).
set -euo pipefail
NS="${NS:-dsbank}"
DEPLOY="${1:-bank-a}"
echo "Current image: $(kubectl -n "$NS" get deploy "$DEPLOY" -o jsonpath='{.spec.template.spec.containers[0].image}')"
echo ">> rollout restart $DEPLOY"
kubectl -n "$NS" rollout restart "deploy/$DEPLOY"
kubectl -n "$NS" rollout status "deploy/$DEPLOY" --timeout=180s
echo ">> rollout undo $DEPLOY"
kubectl -n "$NS" rollout undo "deploy/$DEPLOY"
kubectl -n "$NS" rollout status "deploy/$DEPLOY" --timeout=180s
echo "Ready replicas: $(kubectl -n "$NS" get deploy "$DEPLOY" -o jsonpath='{.status.readyReplicas}')"
