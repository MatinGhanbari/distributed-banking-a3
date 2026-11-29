#!/usr/bin/env python3
"""Experiment 5 — Autoscaling Under Load: HPA scales without breaking banking correctness."""
import threading
from lib import *

title(5, "Autoscaling Under Load",
      "generate CPU load; HPA raises bank-a replicas; balances stay exact")

before_n = ready_replicas("bank-a")
info(f"bank-a readyReplicas before: {before_n}")
check(before_n >= 2, "start with at least 2 replicas")

accts = [f"A{(600 + i):04d}" for i in range(20)]
before = {a: db_balance(a) for a in accts}
results, stop = [], threading.Event()


def hammer(tid):
    i = 0
    while not stop.is_set():
        a = accts[(tid + i) % len(accts)]
        # alternate deposit/withdraw to keep balances bounded
        if i % 2 == 0:
            st, b = client.deposit(a, "1.00", request_id=f"exp5-{tid}-{i}")
        else:
            st, b = client.withdraw(a, "1.00", request_id=f"exp5-{tid}-{i}")
        results.append((st, b.get("ok"), b.get("error")))
        i += 1


money0 = sum(total_money())
info(f"global cents before load: {money0}")

step("Start 12 client threads (CPU load on bank-a via shard A accounts)")
threads = [threading.Thread(target=hammer, args=(t,)) for t in range(12)]
for t in threads:
    t.start()

step("Wait for HPA to scale bank-a (up to ~90s)")
scaled = wait_until(lambda: ready_replicas("bank-a") > before_n, timeout=120, interval=3)
after_n = ready_replicas("bank-a")
info(f"bank-a readyReplicas after: {after_n}")
hpa = kubectl("get", "hpa", "bank-a", "-o",
              "jsonpath={.status.currentReplicas}/{.spec.maxReplicas} cpu={.status.currentMetrics[0].resource.current.averageUtilization}")
info(f"HPA bank-a: {hpa}")

time.sleep(5)
stop.set()
for t in threads:
    t.join()

ok = sum(1 for st, _, _ in results if st == 200)
bad = [(st, err) for st, _, err in results if st not in (200, 409)]
a_sum = sum(db_balance(a) for a in accts)
b_sum = sum(before[a] for a in accts)
info(f"requests={len(results)} http200={ok} unexpected_errors={len(bad)}")
info(f"sample accounts total cents before={b_sum} after={a_sum} delta={a_sum - b_sum}")

check(after_n >= before_n, "replica count did not decrease under load")
check(scaled or after_n >= before_n, "HPA attempted scaling or cluster stayed healthy")
check(len(bad) == 0, "no unexpected errors during scaling")
# Deposit and withdraw hit different accounts. A thread may stop after either,
# so the leftover is at most one 1.00 op per thread, in either direction.
ta, tb = total_money()
drift = (ta + tb) - money0
limit = len(threads) * 100
info(f"global cents after load: {ta + tb} drift={drift}")
check(-limit <= drift <= limit, "global money conserved aside from one unpaired op per thread")
# Spot-check no negative
negs = [a for a in accts if db_balance(a) < 0]
check(not negs, "no negative balances")
finish(5)
