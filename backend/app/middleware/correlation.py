"""Correlation id, request metrics and security headers (pure ASGI-style via BaseHTTPMiddleware)."""
from __future__ import annotations

import time
from collections.abc import Awaitable, Callable

import structlog
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.context import CORRELATION_HEADER, sanitize_correlation_id
from app.core.logging import get_logger
from app.core.metrics import record_request

DOC_PATHS = ("/api/v1/docs", "/openapi.json")


class CorrelationMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        cid = sanitize_correlation_id(request.headers.get(CORRELATION_HEADER))
        request.state.correlation_id = cid
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(correlation_id=cid)
        started = time.perf_counter()
        response = await call_next(request)
        elapsed = time.perf_counter() - started
        response.headers[CORRELATION_HEADER] = cid
        record_request(request.method, response.status_code, elapsed)
        get_logger("access").info(
            "request", method=request.method, path=request.url.path, status=response.status_code,
            duration_ms=round(elapsed * 1000, 1),
        )
        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        response = await call_next(request)
        h = response.headers
        h["X-Content-Type-Options"] = "nosniff"
        sandbox_page = request.url.path.startswith("/api/v1/sandbox/psp/") and "content-security-policy" in h
        if not sandbox_page:  # sandbox pages set their own framing policy (hosted fields are embedded)
            h["X-Frame-Options"] = "DENY"
        h["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        h["Referrer-Policy"] = "no-referrer"
        h["Permissions-Policy"] = "geolocation=(), camera=(), microphone=()"
        if not sandbox_page and not request.url.path.startswith("/api/v1/docs"):
            h["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        if request.url.path.startswith("/api/"):
            h["Cache-Control"] = "no-store"
        return response
