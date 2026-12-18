# ruff: noqa: E501
"""Role matrix over the mounted API: the right persona passes the gate, the wrong one gets 403, anonymous gets 401."""
from __future__ import annotations

import uuid
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

API = "/api/v1"
ANY = str(uuid.uuid4())
PERSONAS = {
    "customer": "daniel@homedirect.test", "care": "sara.care@homedirect.test",
    "crew": "crew.lead@homedirect.test", "admin": "admin@homedirect.test",
}
# (method, path, roles that must NOT be forbidden). Others must receive 403.
MATRIX: list[tuple[str, str, set[str]]] = [
    ("post", "/fit-checks", {"customer"}),
    ("post", "/checkout/quotes", {"customer"}),
    ("post", "/payments/authorizations", {"customer"}),
    ("post", "/orders", {"customer"}),
    ("post", f"/orders/{ANY}/dispatch-scans", {"crew"}),
    ("post", f"/orders/{ANY}/delivery-evidence", {"crew"}),
    ("post", f"/payments/{ANY}/capture", {"admin"}),
    ("post", "/damage-cases", {"customer", "care", "admin"}),
    ("post", f"/damage-cases/{ANY}/evaluations", {"customer", "care", "admin"}),
    ("post", f"/orders/{ANY}/capacity-reservations", {"customer", "care", "admin"}),
]


@pytest.mark.parametrize("method,path,allowed", MATRIX)
def test_rbac_matrix(client: TestClient, seeded: Session, auth_headers: Callable[[str], dict[str, str]], method: str, path: str, allowed: set[str]) -> None:
    anon = getattr(client, method)(f"{API}{path}", json={})
    assert anon.status_code == 401, (path, anon.status_code)
    for role, email in PERSONAS.items():
        r = getattr(client, method)(f"{API}{path}", json={}, headers={**auth_headers(email), "Idempotency-Key": "rbac"})
        if role in allowed:
            assert r.status_code != 403, (path, role, r.status_code)
        else:
            assert r.status_code == 403, (path, role, r.status_code)


def test_crew_and_care_have_no_capture_route(client: TestClient, seeded: Session, auth_headers: Callable[[str], dict[str, str]]) -> None:
    for email in (PERSONAS["crew"], PERSONAS["care"]):
        assert client.post(f"{API}/payments/{ANY}/capture", json={}, headers=auth_headers(email)).status_code == 403


def test_reads_require_authentication(client: TestClient) -> None:
    for path in (f"/orders/{ANY}", f"/orders/{ANY}/job-sheet", f"/orders/{ANY}/asset", f"/orders/{ANY}/status", f"/damage-cases/{ANY}", "/orders"):
        assert client.get(f"{API}{path}").status_code == 401, path
