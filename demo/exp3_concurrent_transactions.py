#!/usr/bin/env python3
"""Experiment 3 — Concurrent Transactions: balances stay correct under parallel load."""
import threading
from lib import *

title(3, "Concurrent Transactions",
      "200 concurrent deposits/withdrawals + contested withdrawals => exact balances, no overdraft")

acct = "A0500"
set_balance(acct, 100_000)  # 1000.00
before = db_balance(acct)
check(before == 100_000, "reset A0500 to 1000.00")

N = 100
results = []


def deposit_worker(i):
    st, b = client.deposit(acct, "1.00", request_id=f"exp3-d-{i}")
    results.append(("d", st, b))


def withdraw_worker(i):
    st, b = client.withdraw(acct, "1.00", request_id=f"exp3-w-{i}")
    results.append(("w", st, b))


step(f"{N} concurrent deposits and {N} concurrent withdrawals of 1.00 on {acct}")
threads = [threading.Thread(target=deposit_worker, args=(i,)) for i in range(N)]
threads += [threading.Thread(target=withdraw_worker, args=(i,)) for i in range(N)]
for t in threads:
    t.start()
for t in threads:
    t.join()

ok_d = sum(1 for kind, st, _ in results if kind == "d" and st == 200)
ok_w = sum(1 for kind, st, _ in results if kind == "w" and st == 200)
after = db_balance(acct)
info(f"ok deposits={ok_d} withdrawals={ok_w}  DB balance={fmt(after)}")
check(ok_d == N and ok_w == N, "all 200 operations succeeded")
check(after == before + (ok_d - ok_w) * 100, "DB balance matches successful ops")

step("30 concurrent withdrawals of 100.00 from account with 200.00 (expect no overdraft)")
set_balance(acct, 20_000)
contested = []


def big_withdraw(i):
    st, b = client.withdraw(acct, "100.00", request_id=f"exp3-big-{i}")
    contested.append((st, b.get("error"), b.get("balance")))


threads = [threading.Thread(target=big_withdraw, args=(i,)) for i in range(30)]
for t in threads:
    t.start()
for t in threads:
    t.join()
ok_big = sum(1 for st, _, _ in contested if st == 200)
fail_big = sum(1 for st, err, _ in contested if st == 409)
final = db_balance(acct)
info(f"ok={ok_big} insufficient={fail_big} final={fmt(final)}")
check(ok_big == 2, "exactly 2 withdrawals of 100.00 succeeded")
check(final == 0, "balance is exactly 0 (no overdraft)")
check(fail_big >= 1, "remaining attempts rejected with INSUFFICIENT_FUNDS")
finish(3)
