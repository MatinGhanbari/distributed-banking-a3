#!/usr/bin/env python3
"""Bonus I — interrupt one worker under load; recover with one writable DB and intact balances."""
import json
import subprocess
import threading
from lib import *

title("B1", "Worker interruption (Bonus I)",
      "cordon/drain one worker under load; committed data intact; never two writable DBs")


def all_nodes():
    return json.loads(subprocess.run(
        ["kubectl", "get", "nodes", "-o", "json"], capture_output=True, text=True, check=True
    ).stdout)["items"]


workers = [n["metadata"]["name"] for n in all_nodes()
           if "node-role.kubernetes.io/control-plane" not in n["metadata"].get("labels", {})]
if len(workers) < 1:
    workers = [n["metadata"]["name"] for n in all_nodes()]
if len(workers) < 2:
    note("fewer than 2 workers detected — drain still validates failover/scheduling behaviour")

target = workers[-1]
note(f"target worker: {target}")

accts = [f"A{(100 + i):04d}" for i in range(10)]
before = {a: db_balance(a) for a in accts}
money0 = sum(total_money())
results, stop = [], threading.Event()


def load(tid):
    i = 0
    while not stop.is_set():
        st, _ = client.deposit(accts[(tid + i) % len(accts)], "1.00")
        results.append(st)
        i += 1
        time.sleep(0.05)


step("Start load")
threads = [threading.Thread(target=load, args=(t,)) for t in range(4)]
for t in threads:
    t.start()
time.sleep(2)

step(f"kubectl cordon {target} && drain --ignore-daemonsets --delete-emptydir-data")
subprocess.run(["kubectl", "cordon", target], check=False)
subprocess.run(["kubectl", "drain", target, "--ignore-daemonsets", "--delete-emptydir-data",
                "--force", "--grace-period=10"], check=False)

time.sleep(8)
for c in ("pg-a", "pg-b", "meta"):
    eps = rw_service_endpoints(c)
    info(f"{c}-rw endpoints: {eps}")
    check(len(eps) <= 1, f"{c}: at most one writable endpoint")

step("Uncordon worker and wait for Ready clusters")
subprocess.run(["kubectl", "uncordon", target], check=False)
for c in ("pg-a", "pg-b", "meta"):
    kubectl("wait", "--for=condition=Ready", f"cluster/{c}", "--timeout=300s", check_rc=False)

time.sleep(5)
stop.set()
for t in threads:
    t.join()

ok = sum(1 for st in results if st == 200)
delta = sum(db_balance(a) - before[a] for a in accts)
money1 = sum(total_money())
info(f"ok={ok} delta={fmt(delta)} global {money0} -> {money1}")
check(delta == ok * 100, "successful deposits applied once")
check(money1 == money0 + ok * 100, "global money conserved")
check(all(len(rw_service_endpoints(c)) == 1 for c in ("pg-a", "pg-b", "meta")),
      "exactly one writable endpoint per cluster after recovery")
finish("B1")
