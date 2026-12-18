"""Global error translator: every failure becomes {"detail": ...}; no internals leak."""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.errors import AppError
from app.core.logging import get_logger


def _json(status: int, detail: object, headers: dict[str, str] | None = None) -> JSONResponse:
    return JSONResponse(status_code=status, content={"detail": detail}, headers=headers)


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        # Client-facing detail is the stable code for coded domain errors, the message for plain ones.
        plain = ("UNAUTHENTICATED", "FORBIDDEN", "BAD_REQUEST", "NOT_FOUND", "RATE_LIMITED")
        detail = exc.message if exc.code in plain else exc.code
        return _json(exc.status_code, detail, exc.headers)

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        return _json(exc.status_code, exc.detail, dict(exc.headers) if exc.headers else None)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        items = [
            {"loc": [str(p) for p in e.get("loc", ())], "msg": str(e.get("msg", "invalid")), "type": str(e.get("type", ""))}
            for e in exc.errors()
        ]
        return _json(422, items)

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        get_logger("errors").error(
            "unhandled_error", error=type(exc).__name__, path=request.url.path,
            correlation_id=getattr(request.state, "correlation_id", None),
        )
        return _json(500, "INTERNAL_ERROR")
