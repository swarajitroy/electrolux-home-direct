from collections.abc import Callable

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.deps import require_roles
from app.core.ratelimit import login_limiter
from app.main import app
from tests.helpers import API, login

DANIEL = "daniel@homedirect.test"


def test_login_me_logout(client: TestClient, seeded: Session) -> None:
    body = login(client, DANIEL)
    assert body["token_type"] == "Bearer"
    headers = {"Authorization": f"Bearer {body['access_token']}"}
    me = client.get(f"{API}/auth/me", headers=headers)
    assert me.status_code == 200 and me.json()["email"] == DANIEL and me.json()["role"] == "customer"
    assert "hashed_password" not in me.json()
    assert client.post(f"{API}/auth/logout", headers=headers).status_code == 204
    assert client.get(f"{API}/auth/me", headers=headers).status_code == 401


def test_all_personas_log_in(client: TestClient, seeded: Session) -> None:
    roles = {
        "lena@homedirect.test": "customer", "sara.care@homedirect.test": "care",
        "crew.lead@homedirect.test": "crew", "admin@homedirect.test": "admin",
    }
    for email, role in roles.items():
        assert login(client, email)["user"]["role"] == role  # type: ignore[index]


def test_wrong_password_and_unknown_user_are_401(client: TestClient, seeded: Session) -> None:
    for email, pw in ((DANIEL, "wrong"), ("nobody@homedirect.test", "wrong")):
        r = client.post(f"{API}/auth/login", json={"email": email, "password": pw})
        assert r.status_code == 401
        assert set(r.json()) == {"detail"}


def test_missing_and_garbage_token_are_401(client: TestClient) -> None:
    assert client.get(f"{API}/auth/me").status_code == 401
    assert client.get(f"{API}/auth/me", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_validation_is_422_with_detail(client: TestClient) -> None:
    r = client.post(f"{API}/auth/login", json={"email": "x"})
    assert r.status_code == 422 and "detail" in r.json()


def test_role_guard_returns_403(client: TestClient, seeded: Session, auth_headers: Callable[[str], dict[str, str]]) -> None:
    from fastapi import APIRouter, Depends

    probe = APIRouter()

    @probe.get("/_probe/admin")
    def _admin(_: object = Depends(require_roles("admin"))) -> dict[str, bool]:
        return {"ok": True}

    app.include_router(probe, prefix=API)
    try:
        assert client.get(f"{API}/_probe/admin", headers=auth_headers(DANIEL)).status_code == 403
        assert client.get(f"{API}/_probe/admin", headers=auth_headers("admin@homedirect.test")).status_code == 200
    finally:
        app.router.routes[:] = [r for r in app.router.routes if getattr(r, "path", "") != f"{API}/_probe/admin"]


def test_login_rate_limited_429(client: TestClient, seeded: Session, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("LOGIN_RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("LOGIN_RATE_LIMIT_ATTEMPTS", "3")
    from app.config import get_settings as gs

    gs.cache_clear()
    try:
        codes = [client.post(f"{API}/auth/login", json={"email": DANIEL, "password": "bad"}).status_code for _ in range(4)]
        assert codes == [401, 401, 401, 429]
        r = client.post(f"{API}/auth/login", json={"email": DANIEL, "password": "bad"})
        assert r.status_code == 429 and "Retry-After" in r.headers
    finally:
        monkeypatch.undo()
        gs.cache_clear()
        login_limiter.reset()


def test_security_headers_and_correlation(client: TestClient) -> None:
    r = client.get("/health", headers={"X-Correlation-ID": "abcdef123456"})
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"
    assert "max-age" in r.headers["Strict-Transport-Security"]
    assert r.headers["X-Correlation-ID"] == "abcdef123456"
    assert client.get("/health").headers["X-Correlation-ID"]


def test_cors_allow_list_not_wildcard(client: TestClient) -> None:
    ok = client.options(
        f"{API}/auth/login",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"},
    )
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    bad = client.options(
        f"{API}/auth/login", headers={"Origin": "http://evil.test", "Access-Control-Request-Method": "POST"}
    )
    assert "access-control-allow-origin" not in bad.headers
    assert get_settings().cors_origin_list
