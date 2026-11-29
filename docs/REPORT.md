# Assignment 3 — Fault-Tolerant Distributed Banking on Kubernetes

**Technical report** (core + Bonus I)

## 1. Architecture and Kubernetes deployment

The system extends Assignment 2 (range sharding A/B, shard-aware gateway, 2PC
coordinator, request-id idempotency) onto Kubernetes.

| Resource | Type | Role |
|---|---|---|
| `gateway` | Deployment + Service + HPA | Sole client entry; Ingress + NodePort `:30080` |
| `coordinator` | Deployment (`replicas: 1`) + NodePort `:30090` | Durable 2PC; single writer to avoid split decisions |
| `bank-a` / `bank-b` | Deployment + HPA | Stateless shard replicas |
| `meta`, `pg-a`, `pg-b` | CloudNativePG `Cluster` (2 instances) | Sync streaming standby, PVC, automatic failover |
| NetworkPolicy | Calico (Minikube `--cni=calico`) | Enforced DB isolation |
| ConfigMap / Secret | — | Runtime config and DB credentials |

```
Client → NodePort/Ingress → gateway → bank Pods (Pod IP registry)
                              └→ coordinator → participants
bank-* → CNPG *-rw Service → primary only (standby never written)
```

Shard-aware routing survives Pod changes because bank Pods **self-register**
into `meta.replicas` (`replica_id=POD_NAME`, `url=http://POD_IP:8000`) and
deregister on `preStop`. The gateway refreshes the registry every 2s and probes
`GET /ready` every 1s; transport errors mark a replica DOWN immediately and
retry on another healthy replica of the same shard (safe under request ids).

## 2. Shard distribution and service communication

- Accounts `A0001–A1000` → shard A / `pg-a`; `A1001–A2000` → shard B / `pg-b`.
- Same-shard transfer: one local ACID transaction on the owning shard.
- Cross-shard transfer: gateway → coordinator → sequential PREPARE (shard order)
  → durable `COMMIT_DECIDED`/`ABORT_DECIDED` → phase-2 until all acks.
- Clients never address Pods or DBs; only the gateway URL.

## 3. Database replication and persistence

Each CNPG cluster runs with `instances: 2`, `minSyncReplicas: 1`, so COMMIT
(and `PREPARE TRANSACTION` WAL) is acknowledged only after the standby flushed
it. Apps use the `*-rw` Service exclusively. On primary Pod deletion, CNPG
promotes the standby and rewires `-rw` to a single endpoint — fencing prevents
two writables. PVCs keep data across Pod recreation.

Failover procedure (experiment 2): delete primary → wait `cluster` Ready →
verify `endpoints/*-rw` length == 1 → SQL balances unchanged → new writes OK.

## 4. Failure handling and transaction recovery

| Failure | Behaviour |
|---|---|
| App Pod kill | Remaining Ready replicas serve; registry drops the dead Pod |
| DB primary kill | CNPG promote; prepared txns survive on sync standby |
| Coordinator crash | Recovery loop: `INITIATED/PREPARING`→abort; `PREPARED`→commit; `*_DECIDED`→resend |
| Uncertain client outcome | HTTP `UNKNOWN` / status query; never report success without acks |

Fault injection (`POST /admin/fault`) forces crashes after prepare / decision /
first ack for experiment 4.

## 5. Autoscaling and rolling updates

- Requests/limits on every container; `metrics-server` enabled in Minikube.
- HPA on `bank-a`, `bank-b`, `gateway` (CPU 50%, min 2).
- RollingUpdate `maxUnavailable: 0`; coordinator uses `Recreate`.
- Experiment 6: `kubectl rollout restart` + `undo` under deposit load; DB delta
  equals successful HTTP 200 count (idempotent retries).

## 6. Security and observability

**Enforced restriction:** NetworkPolicy default-deny; `pg-a` accepts TCP/5432
only from `app=bank-a` (and peer CNPG pods / operator). Gateway/Ingress cannot
open a SQL session to shard DBs.

**Observability:** structured stdout logs (`ROUTE`, `HEALTH`, `TXN`, `RECOVERY`);
Prometheus text at `/metrics` (`http_requests_total`, `bank_txn_events_total`).

## 7. Test methodology and results

Harness: `demo/run_core.sh` with `kubectl` fault injection and **direct SQL**
via `kubectl exec` on CNPG primaries (balances, `sum(balance_cents)`,
`txns.state`, `pg_prepared_xacts`), not merely HTTP.

| # | Result criterion |
|---|---|
| 1 App Pod failure | Surviving replica serves; DB delta == successes |
| 2 Primary DB failure | One `-rw`; committed rows intact |
| 3 Concurrent txns | Exact balance; no overdraft |
| 4 Coordinator interrupt | Recovery to COMMITTED; no false success |
| 5 Autoscaling | Replicas ≥ before; global money conserved |
| 6 Rolling update | Idempotent deposits through rollout/rollback |
| 7 Repeated requests | `duplicate: true`; one effect |

*(Fill measured timings and paste SQL snippets from a live run before submission.)*

## 8. Limitations and Bonus I

- Single coordinator instance (intentional for the A2 recovery model).
- HPA on Minikube may be slow/noisy with low absolute CPU.
- NetworkPolicy requires a supporting CNI (Calico).

**Bonus I:** three-VM cluster; CNPG `instances: 3` with hostname anti-affinity
and MinIO WAL archive (`k8s/bonus-multivm/`). Worker drain under load must keep
a single writable and restore redundancy on the surviving node
(`demo/bonus_worker_interrupt.py`).

## Appendix — reproduce

```bash
./scripts/minikube-up.sh
export BANK_GATEWAY=http://$(minikube -p dsbank ip):30080
export COORD_ADMIN=http://$(minikube -p dsbank ip):30090
demo/run_core.sh --no-reset
```

Image: `matinghanbari/ds-a3-bank:latest` (Docker Hub).
