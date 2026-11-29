#!/usr/bin/env python3
"""Experiment 1 — Application Pod Failure: healthy replicas keep serving."""
import threading
from collections import Counter
from lib import *

title(1, "Application Pod Failure",
      "delete one bank-a Pod under load; remaining replicas serve; balances stay correct")

pods_before = pods("app=bank-a")
check(len(pods_before) >= 2, f"bank-a has >=2 pods (got {len(pods_before)})")
victim = pods_before[0]["metadata"]["name"]
note(f"will delete pod {victim}")

accts = [f"A{(201 + i):04d}" for i in range(8)]
before = {a: db_balance(a) for a in accts}
results, stop = [], threading.Event()


def load(tid):
    i = 0
    while not stop.is_set():
        st, b = client.deposit(accts[(tid + i) % len(accts)], "1.00")
        results.append((st, b.get("replica"), b.get("error")))
        i += 1
        time.sleep(0.03)


step("Start load: 4 threads depositing into A0201..A0208")
threads = [threading.Thread(target=load, args=(t,)) for t in range(4)]
for t in threads:
    t.start()
time.sleep(2)
info(f"replica health: {replica_status()}")

step(f"kubectl delete pod {victim} --grace-period=0")
delete_pod(victim, grace=0)
time.sleep(4)
st_after = replica_status()
info(f"replica health: {st_after}")
info(f"readyReplicas bank-a: {ready_replicas('bank-a')}")

time.sleep(4)
stop.set()
for t in threads:
    t.join()

ok_count = sum(1 for st, _, _ in results if st == 200)
errors = [(st, err) for st, _, err in results if st != 200]
delta = sum(db_balance(a) - before[a] for a in accts)
served = Counter(r for st, r, _ in results if st == 200)
info(f"requests={len(results)} ok={ok_count} failed={len(errors)} served_by={dict(served)}")
info(f"money added in DB: {fmt(delta)} (expect {fmt(ok_count * 100)})")

check(victim not in st_after or st_after.get(victim) == "DOWN",
      "deleted pod is no longer selected as UP")
check(ready_replicas("bank-a") >= 1, "at least one bank-a replica still Ready")
check(ok_count > 0 and len(errors) <= max(2, len(results) // 20),
      "almost all client requests succeeded (brief blips OK)")
check(delta == ok_count * 100, "every successful deposit applied exactly once")
check(any(r != victim for r in served), "traffic served by surviving replica(s)")
finish(1)
