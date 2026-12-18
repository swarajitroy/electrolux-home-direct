"""Application factory."""
from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.middleware.correlation import CorrelationMiddleware, SecurityHeadersMiddleware
from app.middleware.errors import install_error_handlers
from app.routers import API_PREFIX, api_routers, sandbox_routers
from app.routers import health as health_router


def check_migration_head() -> None:
    """Fail fast when the database is not at the Alembic head (migrations build the schema)."""
    from pathlib import Path

    from alembic.config import Config
    from alembic.runtime.migration import MigrationContext
    from alembic.script import ScriptDirectory

    from app.database import engine

    root = Path(__file__).resolve().parents[1]
    cfg = Config(str(root / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "alembic"))
    head = ScriptDirectory.from_config(cfg).get_current_head()
    with engine.connect() as conn:
        current = MigrationContext.configure(conn).get_current_revision()
    if current != head:
        raise RuntimeError(f"Database revision {current} is not head {head}: run `alembic upgrade head`")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    if settings.CHECK_MIGRATIONS_ON_START:
        check_migration_head()
    if settings.SEED_ON_START and not settings.is_production_like:
        from app.database import SessionLocal
        from app.seed import seed_database

        with SessionLocal() as db:
            seed_database(db)
        get_logger("startup").info("seeded")
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.DEBUG)
    docs = not settings.is_production_like
    app = FastAPI(
        title="Electrolux Home Direct API",
        version="0.1.0",
        lifespan=lifespan,
        docs_url=f"{API_PREFIX}/docs" if docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if docs else None,
    )
    install_error_handlers(app)
    # Added innermost-first: security headers, correlation, then CORS outermost.
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(CorrelationMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Correlation-ID"],
        expose_headers=["X-Correlation-ID", "Retry-After"],
    )
    app.include_router(health_router.router)
    for router in [*api_routers, *sandbox_routers(settings.is_production_like)]:
        app.include_router(router, prefix=API_PREFIX)
    return app


app = create_app()
