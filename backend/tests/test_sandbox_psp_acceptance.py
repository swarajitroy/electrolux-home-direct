"""Sandbox payment provider routes: hosted fields, token issue, terms, and absence in production."""
from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient

from app.adapters.stubs.sandbox_psp import TEST_CARDS, outcome_for_token
from app.config import reset_settings_cache
from app.routers import sandbox_routers

BASE = "/api/v1/sandbox/psp"


def test_hosted_fields_page_posts_token_to_parent(client: TestClient) -> None:
    r = client.get(f"{BASE}/hosted-fields")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    assert "postMessage" in r.text and "psp.token" in r.text
    assert "frame-ancestors" in r.headers["content-security-policy"]
    assert "x-frame-options" not in {k.lower() for k in r.headers}
    for number in TEST_CARDS:
        assert number in r.text


def test_pages_have_no_external_hosts(client: TestClient) -> None:
    for path in ("hosted-fields", "terms"):
        text = client.get(f"{BASE}/{path}").text
        assert not re.search(r"(?:src|href|action)=[\"']https?://", text)
        assert "//cdn" not in text


def test_terms_page(client: TestClient) -> None:
    r = client.get(f"{BASE}/terms")
    assert r.status_code == 200 and "<title>" in r.text and "demo" in r.text.lower()


@pytest.mark.parametrize("number,outcome", [(n, o) for n, o in TEST_CARDS.items()])
def test_token_endpoint_maps_test_cards(client: TestClient, number: str, outcome: str) -> None:
    r = client.post(f"{BASE}/tokens", json={"test_card": number})
    assert r.status_code == 201
    body = r.json()
    assert body["outcome"] == outcome and outcome_for_token(body["token"]) == outcome
    assert number not in r.text


def test_token_endpoint_rejects_real_looking_numbers_and_extra_fields(client: TestClient) -> None:
    assert client.post(f"{BASE}/tokens", json={"test_card": "5555555555554444"}).status_code == 422
    assert client.post(f"{BASE}/tokens", json={"test_card": "4242424242424242", "cvv": "123"}).status_code == 422


def test_sandbox_routes_absent_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    assert sandbox_routers(True) == [] and len(sandbox_routers(False)) == 1
    from app.main import create_app

    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("DEBUG", "false")
    monkeypatch.setenv("JWT_SECRET_KEY", "prod-key-0123456789abcdef-real")
    monkeypatch.setenv("EVIDENCE_SIGNING_KEY", "prod-evidence-0123456789abcdef")
    monkeypatch.setenv("PARTNER_CALLBACK_SECRET", "prod-partner-0123456789abcdef")
    monkeypatch.setenv("SEED_DEFAULT_PASSWORD", "prod-seed-0123456789abcdef")
    monkeypatch.setenv("CORS_ORIGINS", "https://shop.example.org")
    reset_settings_cache()
    try:
        prod = TestClient(create_app())
        assert prod.get(f"{BASE}/hosted-fields").status_code == 404
        assert prod.post(f"{BASE}/tokens", json={"test_card": "4242424242424242"}).status_code in (404, 405)
        assert prod.get(f"{BASE}/terms").status_code == 404
    finally:
        monkeypatch.undo()
        reset_settings_cache()
