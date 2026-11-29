"""Helpers for Assignment 3 experiments (kubectl + gateway client)."""
import json
import os
import subprocess
import sys
import time
import urllib.request
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import client  # noqa: E402

NS = os.environ.get("NS", "dsbank")
COORD_ADMIN = os.environ.get("COORD_ADMIN", "http://localhost:30090")
B, DIM, R, G, Y, C, M, X = ("\033[1m", "\033[2m", "\033[31m", "\033[32m", "\033[33m", "\033[36m",
                            "\033[35m", "\033[0m")
_checks = []
SLOW = os.environ.get("SLOW") == "1"
SLOW_STEP = float(os.environ.get("SLOW_STEP", "4"))
_started = datetime.now().astimezone()


def title(num, name, goal):
    line = "═" * 72
    print(f"\n{M}{B}{line}\n  EXPERIMENT {num}: {name}\n{line}{X}")
    print(f"{DIM}  goal: {goal}{X}")


def step(msg, pause=True):
    print(f"\n{C}{B}▶ {msg}{X}", flush=True)
    if SLOW and pause:
        time.sleep(SLOW_STEP)


def info(msg):
    print(f"  {msg}")


def note(msg):
    print(f"  {Y}» {msg}{X}")


def check(cond, msg):
    _checks.append(bool(cond))
    print(f"  {G + '✔' if cond else R + '✘'} {msg}{X}")
    return cond


def finish(num):
    ok = all(_checks) and _checks
    verdict = f"{G}{B}PASS{X}" if ok else f"{R}{B}FAIL{X}"
    print(f"\n  {B}Experiment {num}: {verdict}  ({sum(_checks)}/{len(_checks)} checks){X}", flush=True)
    if SLOW:
        time.sleep(SLOW_STEP)
    sys.exit(0 if ok else 1)


def kubectl(*args, check_rc=True, text=True):
    r = subprocess.run(["kubectl", "-n", NS, *args], capture_output=True, text=text)
    if check_rc and r.returncode != 0:
        raise RuntimeError(f"kubectl {' '.join(args)} failed: {r.stderr}")
    return r.stdout if text else r.stdout


def primary_pod(cluster: str) -> str:
    out = kubectl("get", "pod", "-l", f"cnpg.io/cluster={cluster},cnpg.io/instanceRole=primary",
                  "-o", "jsonpath={.items[0].metadata.name}")
    if not out:
        raise RuntimeError(f"no primary for cluster {cluster}")
    return out


def sql(cluster: str, query: str, db: str | None = None):
    """Query a CNPG cluster primary directly -> list of row tuples (str cells)."""
    dbname = db or ("meta" if cluster == "meta" else "bank")
    pod = primary_pod(cluster)
    # CNPG: local socket is peer-auth as postgres; app role `bank` is TCP + password.
    out = kubectl(
        "exec", pod, "-c", "postgres", "--",
        "env", "PGPASSWORD=bank",
        "psql", "-h", "127.0.0.1", "-U", "bank", "-d", dbname, "-tA", "-F", "|", "-c", query,
    )
    return [tuple(line.split("|")) for line in out.strip().splitlines() if line]


def sql1(cluster, query, db=None):
    rows = sql(cluster, query, db=db)
    return rows[0][0] if rows else None


def logs(deploy_or_pod, since_seconds=300):
    # Prefer deployment logs
    try:
        return kubectl("logs", f"deploy/{deploy_or_pod}", f"--since={since_seconds}s",
                       "--tail=200", check_rc=False) or ""
    except Exception:
        return kubectl("logs", deploy_or_pod, f"--since={since_seconds}s", "--tail=200", check_rc=False) or ""


def money(s):
    whole, _, frac = str(s).partition(".")
    sign = -1 if whole.startswith("-") else 1
    return sign * (abs(int(whole)) * 100 + int((frac + "00")[:2]))


def fmt(c):
    return f"{'-' if c < 0 else ''}{abs(c) // 100}.{abs(c) % 100:02d}"


def db_balance(acct):
    cluster = "pg-a" if int(acct[1:]) <= 1000 else "pg-b"
    v = sql1(cluster, f"SELECT balance_cents FROM accounts WHERE id = '{acct}'")
    return int(v) if v is not None else None


def total_money():
    a = int(sql1("pg-a", "SELECT coalesce(sum(balance_cents),0) FROM accounts"))
    b = int(sql1("pg-b", "SELECT coalesce(sum(balance_cents),0) FROM accounts"))
    return a, b


def set_balance(acct, target_cents):
    cur = db_balance(acct)
    if cur < target_cents:
        client.deposit(acct, fmt(target_cents - cur))
    elif cur > target_cents:
        client.withdraw(acct, fmt(cur - target_cents))
    return db_balance(acct) == target_cents


def admin(method, path, payload=None):
    req = urllib.request.Request(
        COORD_ADMIN + path, method=method,
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=8) as r:
        return json.loads(r.read())


def cluster():
    return client.call("GET", "/cluster")[1]


def replica_status():
    return {r["id"]: r["status"] for r in cluster().get("replicas", [])}


def wait_until(fn, timeout=60, interval=0.5):
    end = time.time() + timeout
    while time.time() < end:
        try:
            v = fn()
            if v:
                return v
        except Exception:
            pass
        time.sleep(interval)
    return None


def pods(label: str):
    out = kubectl("get", "pods", "-l", label, "-o", "json")
    return json.loads(out).get("items", [])


def ready_replicas(deploy: str) -> int:
    out = kubectl("get", "deploy", deploy, "-o", "jsonpath={.status.readyReplicas}")
    return int(out or "0")


def scale(deploy: str, n: int):
    kubectl("scale", f"deploy/{deploy}", f"--replicas={n}")


def delete_pod(name: str, grace=0):
    kubectl("delete", "pod", name, f"--grace-period={grace}", "--wait=false")


def rw_service_endpoints(cluster_name: str):
    """Return endpoints behind the CNPG -rw service (should be exactly one primary)."""
    out = kubectl("get", "endpoints", f"{cluster_name}-rw", "-o", "json", check_rc=False)
    if not out:
        return []
    subsets = json.loads(out).get("subsets") or []
    ips = []
    for s in subsets:
        for a in s.get("addresses") or []:
            ips.append(a.get("ip"))
    return ips
