"""Importable test helpers. Credentials come from the seed source of truth only."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.config import get_settings

API = "/api/v1"


def login(client: TestClient, email: str, password: str | None = None) -> dict[str, object]:
    """Log in through the real endpoint with the seed password; returns the token body."""
    resp = client.post(
        f"{API}/auth/login", json={"email": email, "password": password or get_settings().SEED_DEFAULT_PASSWORD}
    )
    assert resp.status_code == 200, resp.text
    body: dict[str, object] = resp.json()
    return body


def auth_headers_for(client: TestClient, email: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {login(client, email)['access_token']}"}
