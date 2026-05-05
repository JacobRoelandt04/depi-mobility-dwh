"""
In-memory metrics + access-log middleware.

Voldoet aan de rubriek-eis "logging voor functioneel gebruik":

  * Aantal requests per operatie
  * Gemiddelde + maximale responstijd per operatie

`/metrics` exposeert dit als JSON.

We schrijven elke `LOG_METRICS_FLUSH_SECONDS` ook een snapshot naar het
metrics-bestand (zodat er ook een persistent spoor is).
"""

from __future__ import annotations

import asyncio
import logging
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from fastapi import FastAPI, Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings


access_log = logging.getLogger("depi.access")
metrics_log = logging.getLogger("depi.metrics")


@dataclass
class _OpStats:
    count: int = 0
    total_ms: float = 0.0
    max_ms: float = 0.0
    last_status: int = 0
    errors: int = 0

    def record(self, duration_ms: float, status_code: int) -> None:
        self.count += 1
        self.total_ms += duration_ms
        if duration_ms > self.max_ms:
            self.max_ms = duration_ms
        self.last_status = status_code
        if status_code >= 500:
            self.errors += 1

    @property
    def avg_ms(self) -> float:
        return self.total_ms / self.count if self.count else 0.0


_lock = threading.Lock()
_stats: dict[tuple[str, str], _OpStats] = {}
_started_at = time.time()


def _key(method: str, route_path: str) -> tuple[str, str]:
    return (method.upper(), route_path)


def record(method: str, route_path: str, status_code: int, duration_ms: float) -> None:
    with _lock:
        op = _stats.setdefault(_key(method, route_path), _OpStats())
        op.record(duration_ms, status_code)


def snapshot() -> dict[str, Any]:
    with _lock:
        operations = [
            {
                "operation":     f"{m} {p}",
                "method":        m,
                "route":         p,
                "count":         s.count,
                "avg_ms":        round(s.avg_ms, 3),
                "max_ms":        round(s.max_ms, 3),
                "errors":        s.errors,
                "last_status":   s.last_status,
            }
            for (m, p), s in sorted(_stats.items())
        ]
    return {
        "uptime_seconds":   round(time.time() - _started_at, 1),
        "operation_count":  len(operations),
        "operations":       operations,
    }


def reset() -> None:
    """Voor tests."""
    with _lock:
        _stats.clear()


class MetricsMiddleware(BaseHTTPMiddleware):
    """Tikt timings + access-log op elke request."""

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        start = time.perf_counter()
        response: Response | None = None
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        finally:
            elapsed_ms = (time.perf_counter() - start) * 1000

            # FastAPI vult `route` in scope na routing -> levert
            # template-vorm zoals "/counting-points/{counting_point_id}/counts"
            route = request.scope.get("route")
            template = getattr(route, "path", request.url.path)

            record(request.method, template, status_code, elapsed_ms)

            client = request.client.host if request.client else "-"
            access_log.info(
                "%s %s %s %s -> %s in %.2fms",
                client,
                request.method,
                template,
                request.url.query or "",
                status_code,
                elapsed_ms,
            )


# ----- periodic flush task -----

_flush_task: asyncio.Task[Any] | None = None


async def _flush_loop(interval_s: int) -> None:
    while True:
        await asyncio.sleep(interval_s)
        snap = snapshot()
        metrics_log.info(
            "snapshot uptime=%ss ops=%d %s",
            snap["uptime_seconds"],
            snap["operation_count"],
            snap["operations"],
        )


def start_flush_task() -> None:
    """Mount op startup; lazy zodat tests deze niet hoeven."""
    global _flush_task
    if _flush_task is not None:
        return
    interval = get_settings().log_metrics_flush_seconds
    _flush_task = asyncio.create_task(_flush_loop(interval))


async def stop_flush_task() -> None:
    global _flush_task
    if _flush_task is None:
        return
    _flush_task.cancel()
    try:
        await _flush_task
    except (asyncio.CancelledError, Exception):
        pass
    _flush_task = None
