"""Minimal Prometheus-style metrics for observability (no external deps)."""
import time
from collections import Counter

_start = time.time()
_http = Counter()       # (method, path_group, status) -> count
_txn = Counter()        # state/outcome labels
_extra = Counter()


def observe_http(method: str, path: str, status: int):
    group = path.split("?")[0]
    for prefix in ("/balance/", "/accounts/", "/txn/", "/2pc/"):
        if group.startswith(prefix):
            group = prefix.rstrip("/") + "/:id"
            break
    _http[(method.upper(), group, int(status))] += 1


def observe_txn(label: str):
    _txn[label] += 1


def observe(name: str, n: int = 1):
    _extra[name] += n


def render() -> str:
    lines = [
        "# HELP process_uptime_seconds Process uptime",
        "# TYPE process_uptime_seconds gauge",
        f"process_uptime_seconds {time.time() - _start:.0f}",
        "# HELP http_requests_total HTTP requests by method/path/status",
        "# TYPE http_requests_total counter",
    ]
    for (method, path, status), n in sorted(_http.items()):
        lines.append(f'http_requests_total{{method="{method}",path="{path}",status="{status}"}} {n}')
    lines += [
        "# HELP bank_txn_events_total Transaction state events",
        "# TYPE bank_txn_events_total counter",
    ]
    for label, n in sorted(_txn.items()):
        lines.append(f'bank_txn_events_total{{event="{label}"}} {n}')
    lines += [
        "# HELP bank_extra_total Extra counters",
        "# TYPE bank_extra_total counter",
    ]
    for name, n in sorted(_extra.items()):
        lines.append(f'bank_extra_total{{name="{name}"}} {n}')
    return "\n".join(lines) + "\n"


async def http_metrics_middleware(request, call_next):
    response = await call_next(request)
    try:
        observe_http(request.method, request.url.path, response.status_code)
    except Exception:
        pass
    return response
