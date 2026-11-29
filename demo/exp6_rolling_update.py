#!/usr/bin/env python3
"""Experiment 6 — Rolling Update Under Load: rollout + rollback preserve integrity."""
import threading
import uuid
from lib import *

title(6, "Rolling Update Under Load",
      "rolling update and rollback under load; in-flight ops stay idempotent; money conserved")

deploy = "bank-a"
img_before = kubectl("get", "deploy", deploy, "-o",
                     "jsonpath={.spec.template.spec.containers[0].image}")
info(f"current image: {img_before}")

accts = [f"A{(700 + i):04d}" for i in range(10)]
before = {a: db_balance(a) for a in accts}
money0 = sum(total_money())
results, stop = [], threading.Event()


def load(tid):
    i = 0
    while not stop.is_set():
        rid = f"exp6-{tid}-{i}-{uuid.uuid4().hex[:6]}"
        st, b = client.deposit(accts[(tid + i) % len(accts)], "1.00", request_id=rid)
        results.append((rid, st, b.get("duplicate"), b.get("error")))
        i += 1
        time.sleep(0.05)


step("Start background load")
threads = [threading.Thread(target=load, args=(t,)) for t in range(4)]
for t in threads:
    t.start()
time.sleep(2)

step("Trigger rolling restart (kubectl rollout restart) under load")
kubectl("rollout", "restart", f"deploy/{deploy}")
kubectl("rollout", "status", f"deploy/{deploy}", "--timeout=180s")
info(f"readyReplicas after rollout: {ready_replicas(deploy)}")

step("Rollback")
kubectl("rollout", "undo", f"deploy/{deploy}")
kubectl("rollout", "status", f"deploy/{deploy}", "--timeout=180s")

time.sleep(3)
stop.set()
for t in threads:
    t.join()

ok = sum(1 for _, st, _, _ in results if st == 200)
err = [r for r in results if r[1] not in (200,)]
delta = sum(db_balance(a) - before[a] for a in accts)
money1 = sum(total_money())
info(f"ok={ok} failed={len(err)} db_delta={fmt(delta)} expect={fmt(ok * 100)}")
info(f"global money before={money0} after={money1}")

check(ready_replicas(deploy) >= 2, "deployment healthy after rollback")
check(delta == ok * 100, "successful deposits applied exactly once")
check(money1 == money0 + ok * 100, "global money matches successful deposits")
check(len(err) <= max(3, len(results) // 15), "few/no client failures during rollout")
finish(6)
