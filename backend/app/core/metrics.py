"""Minimal in-process request metrics rendered as Prometheus text."""
from __future__ import annotations

import threading
from collections import defaultdict

_lock = threading.Lock()
_requests: dict[tuple[str, int], int] = defaultdict(int)
_totals = {"sum": 0.0, "count": 0.0}


def record_request(method: str, status: int, seconds: float) -> None:
    with _lock:
        _requests[(method, status)] += 1
        _totals["sum"] += seconds
        _totals["count"] += 1


def reset_metrics() -> None:
    with _lock:
        _requests.clear()
        _totals["sum"] = 0.0
        _totals["count"] = 0.0


def render_metrics(extra: dict[str, float] | None = None) -> str:
    lines = ["# TYPE http_requests_total counter"]
    with _lock:
        for (method, status), n in sorted(_requests.items()):
            lines.append(f'http_requests_total{{method="{method}",status="{status}"}} {n}')
        lines.append("# TYPE http_request_duration_seconds summary")
        lines.append(f"http_request_duration_seconds_sum {_totals['sum']:.6f}")
        lines.append(f"http_request_duration_seconds_count {int(_totals['count'])}")
    for name, value in (extra or {}).items():
        lines.append(f"{name} {value}")
    return "\n".join(lines) + "\n"
