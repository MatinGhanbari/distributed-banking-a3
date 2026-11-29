# Distributed Banking — Assignment 3

Fault-tolerant deployment of the Assignment 2 banking platform on Kubernetes
(Minikube), with real PostgreSQL primary/standby replication (CloudNativePG),
self-healing Pods, HPA, rolling updates, NetworkPolicy, and Bonus I multi-VM layout.

Python 3.12 · FastAPI · PostgreSQL 16 · CloudNativePG · Minikube

```
client ──HTTP──► Ingress/NodePort ──► gateway ──► bank-a / bank-b Pods
                                      │              │         │
                                      └─► coordinator     pg-a-rw   pg-b-rw
                                              │           (sync)    (sync)
                                           meta-rw
```

| Workload | Kind | Notes |
|---|---|---|
| `gateway` | Deployment + HPA | only client entry point |
| `coordinator` | Deployment (`replicas: 1`) | durable 2PC log in `meta` |
| `bank-a` / `bank-b` | Deployment + HPA | self-register into `replicas` |
| `meta`, `pg-a`, `pg-b` | CNPG `Cluster` (2 instances) | sync standby, PVC, auto failover |

Correctness from A1/A2 still holds: request ids, row locks, PREPARE TRANSACTION,
coordinator recovery, `UNKNOWN` instead of lying about success.

## Quick start (Minikube)

```bash
# requires: minikube, kubectl, docker
./scripts/minikube-up.sh

# Linux/macOS (or Git Bash):
export BANK_GATEWAY=http://$(minikube -p dsbank ip):30080
export COORD_ADMIN=http://$(minikube -p dsbank ip):30090

# Windows Docker driver: NodePort to the VM IP is often blocked.
# Use port-forward instead:
#   kubectl -n dsbank port-forward svc/gateway 8080:80
#   kubectl -n dsbank port-forward svc/coordinator 8090:8000
#   $env:BANK_GATEWAY="http://127.0.0.1:8080"
#   $env:COORD_ADMIN="http://127.0.0.1:8090"

python client.py balance A0500
python client.py deposit A0500 50
python client.py transfer A0500 A1500 300
python client.py cluster
```

Seed: accounts `A0001`–`A2000`, `1000.00` each.

### Reset / rebuild

```bash
./scripts/reset.sh          # recreate namespace + wait Ready
./scripts/seed-check.sh     # SQL evidence: counts, sums, replication
./scripts/build-push.sh     # docker build (+ push if PUSH=1)
```

## Presentation / demo video

Spoken script (local, not committed): `mine/اسکریپت-ارائه.md`.

```bash
SKIP_BONUS=1 ./scripts/present.sh     # pauses on Enter; skip 3-VM bonus
```

```powershell
$env:SKIP_BONUS = "1"
.\scripts\present.ps1
```

## Experiments (required)

```bash
demo/run_core.sh                # reset + experiments 1..7
PAUSE=1 demo/run_core.sh        # wait for Enter (video)
demo/run_core.sh --no-reset     # against the running cluster
```

| # | Script | Failure injected | Evidence |
|---|---|---|---|
| 1 | `exp1_app_pod_failure.py` | delete bank Pod | healthy replica serves; DB delta == successes |
| 2 | `exp2_primary_db_failure.py` | delete CNPG primary | promote; one `-rw`; balances intact |
| 3 | `exp3_concurrent_transactions.py` | concurrent load | exact balances; no overdraft |
| 4 | `exp4_coordinator_interruption.py` | fault injection mid-2PC | recovery; never false success |
| 5 | `exp5_autoscaling.py` | load + HPA | scale; money conserved |
| 6 | `exp6_rolling_update.py` | rollout + undo | idempotent deposits |
| 7 | `exp7_repeated_requests.py` | same `request_id` | `duplicate: true`; one effect |

## Bonus I — multi-VM cluster

Manifests live under [`k8s/bonus-multivm/`](k8s/bonus-multivm/). Three VMs
(control plane + two workers); each shard DB runs 3 CNPG instances with
local + remote standby and WAL archiving. See that folder’s README.

## Images

Default image: `matinghanbari/ds-a3-bank:latest` (override with `DOCKERHUB_USER` /
kustomize `images:`).

```bash
docker login
./scripts/build-push.sh          # build + docker push
# Minikube loads the image locally inside scripts/minikube-up.sh (no Hub required)
```

Report (Persian PDF): [`docs/گزارش-تمرین-۳.pdf`](docs/گزارش-تمرین-۳.pdf) · English notes: [`docs/REPORT.md`](docs/REPORT.md) · Demo outline: [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md)

## Layout

```
bank/           gateway, coordinator, shard_server, routing, register, metrics
db/             SQL init for meta + shards
k8s/            namespace, CNPG, Deployments, HPA, Ingress, NetworkPolicy
k8s/bonus-multivm/   three-VM overlays
demo/           seven failure experiments
scripts/        minikube-up, reset, seed-check, build-push
client.py       stdlib-only CLI (talks only to the gateway)
```
