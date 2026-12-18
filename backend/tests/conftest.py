"""Shared fixtures. Extend; never add a second database setup.

The test database is SQLite in-memory built with create_all - the only place create_all is allowed.
"""
from __future__ import annotations

import os
from collections.abc import Callable, Iterator

# Configuration BEFORE the app imports: tests never touch the dev database or rate limits.
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["ENVIRONMENT"] = "development"
os.environ["SEED_ON_START"] = "false"
os.environ["CHECK_MIGRATIONS_ON_START"] = "false"
os.environ["LOGIN_RATE_LIMIT_ENABLED"] = "false"
os.environ["SEED_DEFAULT_PASSWORD"] = "HomeDirect!2026"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401  (registers every model on Base before create_all)
from app.core.metrics import reset_metrics
from app.core.ratelimit import login_limiter
from app.database import get_db
from app.main import app as fastapi_app
from app.models.base import Base
from app.workers import registry
from tests.helpers import auth_headers_for, login


@pytest.fixture
def engine() -> Iterator[Engine]:
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    from sqlalchemy import event

    @event.listens_for(eng, "connect")
    def _fk(dbapi_conn, _rec):  # type: ignore[no-untyped-def]
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture
def db_session(engine: Engine) -> Iterator[Session]:
    session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(autouse=True)
def _reset_process_state() -> Iterator[None]:
    login_limiter.reset()
    reset_metrics()
    registry.clear_registry()
    yield
    fastapi_app.dependency_overrides.clear()


@pytest.fixture
def seeded(db_session: Session) -> Session:
    from app.seed import seed_database

    seed_database(db_session)
    return db_session


@pytest.fixture
def client(db_session: Session) -> Iterator[TestClient]:
    fastapi_app.dependency_overrides[get_db] = lambda: db_session
    with TestClient(fastapi_app) as c:
        yield c


@pytest.fixture
def auth_headers(client: TestClient, seeded: Session) -> Callable[[str], dict[str, str]]:
    """auth_headers("daniel@homedirect.test") -> {"Authorization": "Bearer ..."} via the real login."""

    def _headers(email: str) -> dict[str, str]:
        return auth_headers_for(client, email)

    return _headers


__all__ = ["login"]
