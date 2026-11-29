"""Replica self-registration against meta-db (Kubernetes Downward API).

On startup the bank Pod upserts itself into `replicas` with
  replica_id = POD_NAME, url = http://POD_IP:8000
so the Gateway/Coordinator pick it up without hardcoded DNS names.
On SIGTERM / preStop the Pod disables itself so routing stops before the process dies.
"""
import atexit
import os
import signal
import threading
import time

import psycopg

META_DSN = os.environ.get("META_DSN", "")
REPLICA_ID = os.environ.get("REPLICA_ID") or os.environ.get("POD_NAME", "")
SHARD_ID = os.environ.get("SHARD_ID", "")
POD_IP = os.environ.get("POD_IP", "")
PORT = int(os.environ.get("PORT", "8000"))
URL = os.environ.get("REPLICA_URL") or (f"http://{POD_IP}:{PORT}" if POD_IP else "")
HEARTBEAT = float(os.environ.get("REGISTER_HEARTBEAT", "5"))

_stop = threading.Event()
_started = False


def _upsert(enabled: bool):
    if not (META_DSN and REPLICA_ID and SHARD_ID and URL):
        return
    with psycopg.connect(META_DSN, autocommit=True, connect_timeout=3) as c:
        c.execute(
            "INSERT INTO replicas (replica_id, shard_id, url, enabled) VALUES (%s, %s, %s, %s) "
            "ON CONFLICT (replica_id) DO UPDATE SET shard_id = EXCLUDED.shard_id, "
            "url = EXCLUDED.url, enabled = EXCLUDED.enabled",
            (REPLICA_ID, SHARD_ID, URL, enabled),
        )


def register(log=None):
    """Block until the first successful registration, then heartbeat in the background."""
    global _started
    if not META_DSN:
        if log:
            log.info("META_DSN unset — skipping replica registration")
        return
    while not _stop.is_set():
        try:
            _upsert(True)
            if log:
                log.info("REGISTERED %s shard=%s url=%s", REPLICA_ID, SHARD_ID, URL)
            break
        except Exception as e:
            if log:
                log.info("waiting to register: %s", e)
            time.sleep(1)
    _started = True

    def loop():
        while not _stop.wait(HEARTBEAT):
            try:
                _upsert(True)
            except Exception as e:
                if log:
                    log.info("register heartbeat failed: %s", e)

    threading.Thread(target=loop, daemon=True).start()


def deregister(log=None):
    _stop.set()
    if not _started:
        return
    try:
        _upsert(False)
        if log:
            log.info("DEREGISTERED %s", REPLICA_ID)
    except Exception as e:
        if log:
            log.info("deregister failed: %s", e)


def install_signal_handlers(log=None):
    """Ensure deregister runs on SIGTERM (Kubernetes shutdown) and process exit."""

    def _handler(signum, _frame):
        deregister(log)
        # Re-raise default behaviour after cleanup.
        signal.signal(signum, signal.SIG_DFL)
        os.kill(os.getpid(), signum)

    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            signal.signal(sig, _handler)
        except Exception:
            pass
    atexit.register(deregister, log)
