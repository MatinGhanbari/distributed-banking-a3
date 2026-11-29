# Demo video script (≤ 20 minutes)

**Spoken lines (Persian, beat-by-beat):** `mine/اسکریپت-ارائه.md` (local).

**Driver (pauses on Enter):**

```bash
./scripts/present.sh                 # Git Bash / WSL
SKIP_BONUS=1 ./scripts/present.sh    # Minikube single node
```

```powershell
$env:SKIP_BONUS = "1"
.\scripts\present.ps1
```

Or record with `PAUSE=1 SLOW=1 demo/run_core.sh`.

1. **Cluster inventory (1–2 min)**  
   `kubectl -n dsbank get pods,svc,pvc,cluster,hpa,ingress -o wide`  
   Show Stateful CNPG pods, Deployments, PVCs, NodePort 30080/30090.

2. **Normal operations (2 min)**  
   `python client.py balance/deposit/withdraw`  
   same-shard + cross-shard `transfer`  
   `python client.py cluster` — shard map + replica health  
   Gateway logs: `ROUTE ... shard= ... replica=`

3. **DB replication (1–2 min)**  
   `kubectl -n dsbank get cluster pg-a -o yaml | findstr ready`  
   `scripts/seed-check.sh` — counts/sums; mention sync standby.

4. **Failures (5–6 min)** — experiments 1, 2, 4  
   Pod delete; primary delete; coordinator fault injection  
   After each: SQL balances / `txns` / `pg_prepared_xacts`.

5. **Autoscaling (2 min)** — experiment 5  
   Show HPA current/desired before & after load.

6. **Rolling update + rollback (2 min)** — experiment 6 / `scripts/rollout-demo.sh`

7. **Idempotent retries + NetworkPolicy (2 min)** — experiment 7  
   Replay `request_id`; briefly show NetworkPolicy (`pg-a` only from `bank-a`).

8. **Bonus I (if recorded)**  
   Three nodes; pods spread; drain one worker under load; one `-rw`; balances OK.
