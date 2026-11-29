#!/usr/bin/env python3
"""Experiment 7 — Repeated Client Requests: no duplicate transaction effects."""
import uuid
from lib import *

title(7, "Repeated Client Requests",
      "same request_id replayed for local + cross-shard ops => one effect, duplicate:true")

acct = "A0555"
src, dst = "A0556", "A1556"
set_balance(acct, 100_000)
set_balance(src, 100_000)
set_balance(dst, 100_000)
b0 = db_balance(acct)
s0, d0 = db_balance(src), db_balance(dst)

rid_dep = f"exp7-dep-{uuid.uuid4().hex[:8]}"
step(f"deposit 50.00 with request_id={rid_dep} — send twice")
st1, r1 = client.deposit(acct, "50.00", request_id=rid_dep)
st2, r2 = client.deposit(acct, "50.00", request_id=rid_dep)
info(f"1st: HTTP {st1} bal={r1.get('balance')} dup={r1.get('duplicate')}")
info(f"2nd: HTTP {st2} bal={r2.get('balance')} dup={r2.get('duplicate')}")
check(st1 == 200 and st2 == 200, "both deposit calls HTTP 200")
check(r2.get("duplicate") is True, "second deposit marked duplicate")
check(db_balance(acct) == b0 + 5000, "balance increased exactly once by 50.00")

rid_tx = f"exp7-tx-{uuid.uuid4().hex[:8]}"
step(f"cross-shard transfer 30.00 request_id={rid_tx} — send twice")
st3, r3 = client.transfer(src, dst, "30.00", request_id=rid_tx)
# Wait if PENDING
if r3.get("status") == "PENDING":
    wait_until(lambda: client.status(request_id=rid_tx)[1].get("status") in ("COMMITTED", "ABORTED"), 30)
    st3, r3 = client.status(request_id=rid_tx)
st4, r4 = client.transfer(src, dst, "30.00", request_id=rid_tx)
info(f"1st transfer: status={r3.get('status')} txn={str(r3.get('txn_id', ''))[:8]}")
info(f"2nd transfer: status={r4.get('status')} dup={r4.get('duplicate')}")
check(r3.get("status") == "COMMITTED" or r3.get("ok"), "first transfer committed")
check(r4.get("duplicate") is True or r4.get("txn_id") == r3.get("txn_id"),
      "second transfer returns existing txn (idempotent)")
check(db_balance(src) == s0 - 3000 and db_balance(dst) == d0 + 3000,
      "cross-shard balances moved exactly once")

# txn row count for that request_id
n = sql1("meta", f"SELECT count(*) FROM txns WHERE request_id = '{rid_tx}'")
check(n == "1", "exactly one txn row for the repeated cross-shard request_id")
finish(7)
