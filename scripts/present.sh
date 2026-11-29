#!/usr/bin/env bash
# Guided presentation / demo recording. Pauses for Enter between spoken beats.
#   ./scripts/present.sh
#   SKIP_BONUS=1 ./scripts/present.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
NS="${NS:-dsbank}"
PROFILE="${MINIKUBE_PROFILE:-dsbank}"
B=$'\033[1m'; C=$'\033[36m'; Y=$'\033[33m'; X=$'\033[0m'

pause() {
  echo
  echo "${Y}${B}[$1]${X} $2"
  read -rp "${C}  (Enter = next) ${X}"
}

PY=python3
command -v python3 >/dev/null 2>&1 || PY=python

run() {
  echo "${C}\$ $*${X}"
  eval "$@" || true
}

if [[ -z "${BANK_GATEWAY:-}" ]]; then
  IP="$(minikube -p "$PROFILE" ip 2>/dev/null || true)"
  if [[ -n "$IP" ]]; then
    export BANK_GATEWAY="http://${IP}:30080"
    export COORD_ADMIN="http://${IP}:30090"
  fi
fi
echo "BANK_GATEWAY=${BANK_GATEWAY:-unset}  COORD_ADMIN=${COORD_ADMIN:-unset}"
echo "Spoken script: mine/اسکریپت-ارائه.md  (local, not in git)"

pause "0" "Intro: Assignment 2 on Kubernetes. Point at GitHub + Docker Hub image name."

pause "1" "Cluster inventory: Pods, Services, PVCs, CNPG, NodePort."
run "kubectl -n $NS get pods,svc,pvc,hpa,ingress -o wide"
run "kubectl -n $NS get cluster"
run "kubectl -n $NS get endpoints pg-a-rw pg-b-rw meta-rw"

pause "2" "Normal banking ops. Also show gateway logs in another terminal."
run "$PY client.py balance A0500"
run "$PY client.py deposit A0500 50"
run "$PY client.py withdraw A0500 20.50"
run "$PY client.py transfer A0001 A0002 10"
run "$PY client.py transfer A0500 A1500 300"
run "$PY client.py cluster"

pause "3" "Replication / seed evidence."
run "$ROOT/scripts/seed-check.sh"

pause "4a" "App Pod failure."
run "$PY demo/exp1_app_pod_failure.py"

pause "4b" "Primary DB failure."
run "$PY demo/exp2_primary_db_failure.py"

pause "4c" "Coordinator interruption."
run "$PY demo/exp4_coordinator_interruption.py"

pause "5" "HPA under load. Show hpa before and after."
run "kubectl -n $NS get hpa"
run "$PY demo/exp5_autoscaling.py"
run "kubectl -n $NS get hpa"

pause "6" "Rolling update + rollback."
run "$PY demo/exp6_rolling_update.py"

pause "7" "Idempotent retries + NetworkPolicy."
run "$PY demo/exp7_repeated_requests.py"
run "kubectl -n $NS get networkpolicy"
run "kubectl -n $NS describe networkpolicy pg-a"

if [[ "${SKIP_BONUS:-0}" != "1" ]]; then
  pause "8" "Bonus I: nodes + worker interrupt (skip if single-node Minikube)."
  run "kubectl get nodes -o wide"
  run "$PY demo/bonus_worker_interrupt.py"
fi

pause "9" "Close: correctness rules, GitHub, Docker Hub."
echo "${B}Done.${X}"
