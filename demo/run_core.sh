#!/usr/bin/env bash
# Runs the 7 required A3 experiments in order.
#   demo/run_core.sh              reset + experiments 1-7
#   demo/run_core.sh --no-reset   use the running cluster
#   PAUSE=1 demo/run_core.sh      wait for Enter before each experiment
#   SLOW=1  demo/run_core.sh      video pacing
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$(cd .. && pwd)"
B=$'\033[1m'; G=$'\033[32m'; R=$'\033[31m'; C=$'\033[36m'; X=$'\033[0m'
start=$(date +%s)

if [[ -z "${BANK_GATEWAY:-}" ]]; then
  IP="$(minikube -p "${MINIKUBE_PROFILE:-dsbank}" ip 2>/dev/null || true)"
  if [[ -n "$IP" ]]; then
    export BANK_GATEWAY="http://${IP}:30080"
    export COORD_ADMIN="http://${IP}:30090"
  fi
fi
echo "${C}BANK_GATEWAY=${BANK_GATEWAY:-unset}  COORD_ADMIN=${COORD_ADMIN:-unset}${X}"

if [[ "${1:-}" != "--no-reset" ]]; then
  echo "${C}${B}▶ Fresh deployment: scripts/reset.sh${X}"
  "$ROOT/scripts/reset.sh" || { echo "${R}reset failed${X}"; exit 1; }
fi

names=("Application Pod Failure" "Primary Database Failure" "Concurrent Transactions"
       "Coordinator Interruption" "Autoscaling Under Load"
       "Rolling Update Under Load" "Repeated Client Requests")
files=(exp1_app_pod_failure.py exp2_primary_db_failure.py exp3_concurrent_transactions.py
       exp4_coordinator_interruption.py exp5_autoscaling.py exp6_rolling_update.py
       exp7_repeated_requests.py)
results=()
for i in "${!files[@]}"; do
  [[ "${PAUSE:-0}" == 1 ]] && read -rp "${C}[Enter] experiment $((i+1)): ${names[$i]}${X}"
  if python3 "${files[$i]}"; then results+=("PASS"); else results+=("FAIL"); fi
  if [[ "${SLOW:-0}" == 1 ]]; then sleep 4; else sleep 1; fi
done
echo
echo "${B}════════════════════ SUMMARY ════════════════════${X}"
fail=0
for i in "${!files[@]}"; do
  if [[ ${results[$i]} == PASS ]]; then col=$G; else col=$R; fail=1; fi
  printf "  %d. %-38s %s%s%s\n" $((i+1)) "${names[$i]}" "$col$B" "${results[$i]}" "$X"
done
echo "  total time: $(( $(date +%s) - start ))s"
exit $fail
