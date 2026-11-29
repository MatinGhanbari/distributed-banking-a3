#!/usr/bin/env python3
"""Experiment 4 — Coordinator Interruption: unresolved 2PC recovered correctly."""
import uuid
from lib import *

title(4, "Coordinator Interruption",
      "coordinator dies after durable COMMIT decision; recovery completes; client never sees false success")


def pending(cluster):
    return sql1(cluster, "SELECT count(*) FROM pg_prepared_xacts")


def crash_case(mode, src, dst, amount, label):
    a, b = db_balance(src), db_balance(dst)
    rid = f"exp4-{mode}-{uuid.uuid4().hex[:8]}"
    step(f"{label}: arm fault '{mode}', transfer {src} -> {dst} {amount}")
    admin("POST", "/admin/fault", {"mode": mode})
    st, r = client.transfer(src, dst, amount, request_id=rid)
    info(f"client got HTTP {st}: status={r.get('status')}  ({str(r.get('message', ''))[:80]})")
    check(r.get("status") == "UNKNOWN" and not r.get("ok"),
          "client is NOT told success (outcome unknown)")

    # Coordinator process exited via os._exit — Deployment recreates the Pod.
    step("Wait while coordinator Pod is gone / restarting; query status")
    time.sleep(2)
    stq, q = client.status(request_id=rid)
    info(f"status while recovering -> HTTP {stq} status={q.get('status')}")
    check(q.get("status") in ("UNKNOWN", "PENDING", "COMMITTED"),
          "status is UNKNOWN/PENDING until recovery finishes (never fabricated success)")

    state = sql1("meta", f"SELECT state || ' acks=' || acks::text FROM txns WHERE request_id = '{rid}'")
    info(f"meta txns: {state}")
    info(f"prepared_xacts pg-a={pending('pg-a')} pg-b={pending('pg-b')}")
    s0 = state or ""

    step("Wait for coordinator Ready + recovery loop")
    wait_until(lambda: ready_replicas("coordinator") >= 1, timeout=120)
    # Clear sticky fault mode on the new process (env is empty; in-memory mode may be None)
    try:
        admin("POST", "/admin/fault", {"mode": None})
    except Exception:
        pass
    final = wait_until(
        lambda: (lambda s: s if s.get("status") in ("COMMITTED", "ABORTED") else None)(
            client.status(request_id=rid)[1]),
        timeout=90,
    ) or {}
    history = [h.get("state") for h in final.get("history", [])]
    info(f"txn status now: {final.get('status')}  history={history}")
    info(f"balances {src}={fmt(db_balance(src))} {dst}={fmt(db_balance(dst))}")
    check(final.get("status") == "COMMITTED", "transaction COMMITTED after recovery (never flipped to ABORT)")
    check(db_balance(src) == a - money(amount) and db_balance(dst) == b + money(amount),
          "both sides applied exactly once")
    check(pending("pg-a") == "0" and pending("pg-b") == "0", "no prepared transactions left")
    return s0, history


s0, hist = crash_case("after_first_ack", "A0800", "A1800", "200.00", "Scenario C (COMMIT decided, partial acks)")
# Recovery often finishes before the meta read, so the row is already COMPLETED.
# The durable decision is still in the txn history.
check("COMMIT_DECIDED" in s0 or "COMMIT_DECIDED" in hist,
      "crash point left COMMIT_DECIDED durable in meta-db")
s0, hist = crash_case("after_prepared", "A0801", "A1801", "100.00", "Scenario B (all prepared, no decision yet)")
check("PREPARED" in s0 or "COMMIT_DECIDED" in hist or "COMMIT" in (sql1("meta",
      "SELECT state FROM txns WHERE request_id LIKE 'exp4-after_prepared%' ORDER BY created_at DESC LIMIT 1") or ""),
      "recovery continued from PREPARED/COMMIT path")
finish(4)
