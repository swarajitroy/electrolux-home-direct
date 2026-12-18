# ruff: noqa: E501
from __future__ import annotations

from collections.abc import Callable

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.commerce import Order

Headers = Callable[[str], dict[str, str]]
DANIEL, LENA, CARE, CREW = "daniel@homedirect.test", "lena@homedirect.test", "sara.care@homedirect.test", "crew.lead@homedirect.test"


def _id(db: Session, ref: str) -> str:
    return str(db.scalars(select(Order).where(Order.reference == ref)).one().id)


def test_delivered_paid_order_status(client: TestClient, seeded: Session, auth_headers: Headers) -> None:
    r = client.get(f"/api/v1/orders/{_id(seeded, 'HD-SAMPLE-0002')}/status", headers=auth_headers(DANIEL))
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["delivered_at"] and b["collection"]["status"] in ("collected", "declined", "exceptioned", "not_requested")
    assert b["payment_label"] == "Paid" and b["asset"]["registration_status"] == "registered"
    assert {m["kind"] for m in b["messages"]} >= {"reminder", "eta"}
    assert all({"kind", "channel", "status", "body", "sent_at"} <= set(m) for m in b["messages"])
    assert b["needs_attention"] is False
    assert "certificate" not in r.text.lower()


def test_payment_problem_needs_attention(client: TestClient, seeded: Session, auth_headers: Headers) -> None:
    b = client.get(f"/api/v1/orders/{_id(seeded, 'HD-SAMPLE-0003')}/status", headers=auth_headers(CARE)).json()
    assert b["payment_label"] == "Payment problem" and b["needs_attention"] is True


def test_payment_due_and_not_delivered(client: TestClient, seeded: Session, auth_headers: Headers) -> None:
    b = client.get(f"/api/v1/orders/{_id(seeded, 'HD-SAMPLE-0004')}/status", headers=auth_headers(CREW)).json()
    assert b["payment_label"] == "Payment due" and b["delivered_at"] is None and b["collection"] is None


def test_access_control(client: TestClient, seeded: Session, auth_headers: Headers) -> None:
    url = f"/api/v1/orders/{_id(seeded, 'HD-SAMPLE-0002')}/status"
    assert client.get(url).status_code == 401
    assert client.get(url, headers=auth_headers(LENA)).status_code == 403
    assert client.get(f"/api/v1/orders/{'0' * 8}-0000-0000-0000-{'0' * 12}/status", headers=auth_headers(CARE)).status_code == 404
