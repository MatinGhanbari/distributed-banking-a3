# Bonus I — Multi-VM Kubernetes

Three machines:

| VM | Role |
|---|---|
| VM1 | control plane |
| VM2 | worker |
| VM3 | worker |

## Topology (per shard)

- **Primary** on one worker
- **Local standby** on the *same* worker (independent PVC)
- **Remote standby** on the other worker (independent storage)
- **WAL archive / backup** via CNPG `BarmanObjectStore` or local PVC archive (see `backup.yaml`)

Affinity rules in `pg-a.yaml` / `pg-b.yaml` place one replica with the primary
(`podAffinity`) and one on the opposite worker (`podAntiAffinity`).

Application Deployments use `topologySpreadConstraints` so bank Pods land on
both workers.

## Bring-up sketch

```bash
# on VM1 (kubeadm or k3s server), join VM2/VM3 as workers
kubectl label node worker-1 node-role.dsbank/worker=a
kubectl label node worker-2 node-role.dsbank/worker=b

kubectl apply -f https://raw.githubusercontent.com/cloudnative-pg/cloudnative-pg/release-1.25/releases/cnpg-1.25.1.yaml
kubectl apply -k ../   # core namespace + secrets + config
kubectl apply -k .     # overlays: 3-instance DBs + affinity + backup

# under load, interrupt a worker:
#   VBoxManage controlvm worker-2 poweroff
# or: ssh worker-2 sudo poweroff
# Verify: only one -rw endpoint, balances intact, standby rebuilds on surviving node.
```

## Failure experiment

```bash
python demo/bonus_worker_interrupt.py
```

Expect: services move to the healthy worker, committed balances preserved,
never two writable primaries, redundancy restored when the node returns (or a
new standby is scheduled).
