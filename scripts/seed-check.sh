#!/usr/bin/env bash
# Verify seeded balances and replication status via kubectl exec.
set -euo pipefail
NS="${NS:-dsbank}"

sql() {
  local cluster="$1"; shift
  local primary
  primary="$(kubectl -n "$NS" get pod -l "cnpg.io/cluster=${cluster},cnpg.io/instanceRole=primary" -o jsonpath='{.items[0].metadata.name}')"
  kubectl -n "$NS" exec "$primary" -c postgres -- env PGPASSWORD=bank psql -h 127.0.0.1 -U bank -d "$1" -tA -c "$2"
}

echo "meta map_epoch: $(sql meta meta 'SELECT epoch FROM map_epoch')"
echo "meta ranges:    $(sql meta meta 'SELECT shard_id||chr(58)||range_lo||chr(45)||range_hi FROM shard_ranges ORDER BY range_lo' | tr '\n' ' ')"
echo "pg-a accounts:  $(sql pg-a bank 'SELECT count(*), sum(balance_cents) FROM accounts')"
echo "pg-b accounts:  $(sql pg-b bank 'SELECT count(*), sum(balance_cents) FROM accounts')"
echo "replicas:       $(sql meta meta 'SELECT count(*) FILTER (WHERE enabled) FROM replicas')"
for c in meta pg-a pg-b; do
  echo "--- $c replication ---"
  kubectl -n "$NS" get cluster "$c" -o jsonpath='{.status.phase} ready={.status.readyInstances}/{.status.instances}{"\n"}'
done
