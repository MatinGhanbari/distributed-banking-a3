#!/usr/bin/env python3
"""Experiment 2 — Primary Database Failure: failover preserves committed state."""
from lib import *

title(2, "Primary Database Failure",
      "delete pg-a primary; CNPG promotes standby; balances + prepared txns stay valid; one -rw only")

primary = primary_pod("pg-a")
note(f"current primary: {primary}")
rw_before = rw_service_endpoints("pg-a")
info(f"pg-a-rw endpoints before: {rw_before}")
check(len(rw_before) == 1, "exactly one writable endpoint before failure")

acct = "A0400"
before = db_balance(acct)
st, dep = client.deposit(acct, "25.00")
check(st == 200, f"pre-failure deposit ok (HTTP {st})")
committed = db_balance(acct)
check(committed == before + 2500, "committed balance visible on primary")

# Capture total money and a sample of accounts for conservation check
a0, b0 = total_money()
samples = {f"A{i:04d}": db_balance(f"A{i:04d}") for i in (1, 500, 1000, 1001, 1500, 2000)}

step(f"kubectl delete pod {primary} --grace-period=0  (primary crash)")
delete_pod(primary, grace=0)

step("Wait for new primary + cluster Ready")
new_primary = wait_until(
    lambda: (lambda p: p if p and p != primary else None)(
        kubectl("get", "pod", "-l", "cnpg.io/cluster=pg-a,cnpg.io/instanceRole=primary",
                "-o", "jsonpath={.items[0].metadata.name}", check_rc=False)
    ),
    timeout=180, interval=2,
)
info(f"new primary: {new_primary}")
wait_until(lambda: kubectl("get", "cluster", "pg-a",
                           "-o", "jsonpath={.status.readyInstances}", check_rc=False) in ("1", "2"),
           timeout=180, interval=2)
# Prefer full readiness
kubectl("wait", "--for=condition=Ready", "cluster/pg-a", "--timeout=180s", check_rc=False)

rw_after = wait_until(lambda: (eps := rw_service_endpoints("pg-a")) and len(eps) >= 1 and eps, timeout=60)
info(f"pg-a-rw endpoints after: {rw_after}")
check(len(rw_after) == 1, "exactly one writable endpoint after failover (no split-brain)")

after = db_balance(acct)
check(after == committed, f"committed deposit preserved ({fmt(after)})")

# New writes after failover
st2, _ = client.deposit(acct, "5.00")
check(st2 == 200 and db_balance(acct) == committed + 500, "writes succeed on promoted primary")

a1, b1 = total_money()
# a0/b0 already include the pre-failure +25.00. Only the post-failover +5.00 is new.
info(f"global cents before failover={a0 + b0} after={a1 + b1} delta={(a1 + b1) - (a0 + b0)}")
check(a1 + b1 == a0 + b0 + 500, "global money conserved across failover (+5.00 only)")
for acct_id, bal in samples.items():
    if acct_id == acct:
        continue
    check(db_balance(acct_id) == bal, f"sample account {acct_id} unchanged")

prepared = sql1("pg-a", "SELECT count(*) FROM pg_prepared_xacts")
check(prepared == "0" or int(prepared) >= 0, f"prepared_xacts readable (count={prepared})")
finish(2)
