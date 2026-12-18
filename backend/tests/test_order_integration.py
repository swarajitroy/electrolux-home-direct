"""FR-006 over HTTP: quote -> payment -> order, reads, roles."""
from __future__ import annotations

from collections.abc import Callable

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.stubs.erp_stub import ErpStub
from app.adapters.stubs.pim_stub import DEFAULT_PRODUCTS, PimStub
from app.core.timeutil import utcnow
from app.main import app
from app.models.commerce import CapacityWindow
from app.routers.capacity import _tms
from app.routers.catalogue import get_erp_adapter, get_pim_adapter

API = "/api/v1"
DANIEL = "daniel@homedirect.test"
Hdrs = Callable[[str], dict[str, str]]


def stubs() -> None:
    app.dependency_overrides[get_pim_adapter] = lambda: PimStub()
    app.dependency_overrides[get_erp_adapter] = lambda: ErpStub()
    _tms.holds.clear()
    _tms.refuse_holds = False
    _tms.refuse_commits = False
    _tms.commit_mode = "ok"


def place_order(client: TestClient, db: Session, headers: dict[str, str], key: str = "o1") -> dict[str, object]:
    size = next(p.size_class for p in DEFAULT_PRODUCTS if p.sku == "FRIDGE-FF-600")
    window = db.scalars(select(CapacityWindow).where(
        CapacityWindow.size_class == size, CapacityWindow.remaining_capacity > 1, CapacityWindow.starts_at > utcnow()
    ).order_by(CapacityWindow.starts_at)).first()
    assert window is not None
    q = client.post(f"{API}/checkout/quotes", headers=headers, json={
        "postcode": "HD1 1AA", "sku": "FRIDGE-FF-600", "window_id": str(window.id),
        "services": {"installation": True, "haul_away": True},
    })
    assert q.status_code == 201, q.text
    quote = q.json()
    p = client.post(f"{API}/payments/authorizations", headers={**headers, "Idempotency-Key": f"p-{key}"}, json={
        "checkout_quote_id": quote["id"], "payment_token": "tok_test_approve",
        "amount_minor": quote["amounts"]["total_minor"], "currency": quote["amounts"]["currency"],
    })
    assert p.status_code == 201, p.text
    r = client.post(f"{API}/orders", headers={**headers, "Idempotency-Key": key},
                    json={"checkout_quote_id": quote["id"], "payment_id": p.json()["id"]})
    assert r.status_code == 201, r.text
    body: dict[str, object] = r.json()
    return body


def test_create_read_and_scope(client: TestClient, auth_headers: Hdrs, seeded: Session) -> None:
    stubs()
    h = auth_headers(DANIEL)
    order = place_order(client, seeded, h)
    assert str(order["reference"]).startswith("HD-") and order["status"] == "created"
    detail = client.get(f"{API}/orders/{order['id']}", headers=h)
    assert detail.status_code == 200
    names = [e["name"] for e in detail.json()["timeline"]]
    assert "order.created" in names
    assert client.get(f"{API}/orders/{order['id']}", headers=auth_headers("sara.care@homedirect.test")).status_code == 200
    assert client.get(f"{API}/orders/{order['id']}", headers=auth_headers("lena@homedirect.test")).status_code == 403
    mine = client.get(f"{API}/orders", headers=h).json()
    assert mine["total"] == len(mine["items"]) >= 6
    assert client.get(f"{API}/orders", headers=auth_headers("lena@homedirect.test")).json() == {"items": [], "total": 0}
    assert client.get(f"{API}/orders", headers=auth_headers("crew.lead@homedirect.test")).json()["total"] >= 6
    assert client.get(f"{API}/orders").status_code == 401


def test_create_requires_customer_and_key(client: TestClient, auth_headers: Hdrs, seeded: Session) -> None:
    stubs()
    body = {"checkout_quote_id": "00000000-0000-0000-0000-000000000001", "payment_id": "00000000-0000-0000-0000-000000000002"}
    assert client.post(f"{API}/orders", json=body).status_code == 401
    assert client.post(f"{API}/orders", json=body, headers=auth_headers("sara.care@homedirect.test")).status_code == 403
    assert client.post(f"{API}/orders", json=body, headers=auth_headers(DANIEL)).status_code == 400
    r = client.post(f"{API}/orders", json=body, headers={**auth_headers(DANIEL), "Idempotency-Key": "x"})
    assert r.status_code == 404


def test_seeded_orders(client: TestClient, auth_headers: Hdrs, seeded: Session) -> None:
    h = auth_headers(DANIEL)
    items = {o["reference"]: o for o in client.get(f"{API}/orders", headers=h).json()["items"]}
    assert items["HD-SAMPLE-0001"]["status"] == "job_sheet_issued"
    assert items["HD-SAMPLE-0003"]["payment_status"] == "capture_failed"
    d = client.get(f"{API}/orders/{items['HD-SAMPLE-0005']['id']}", headers=h).json()
    assert d["booking"]["status"] == "failed" and d["status"] == "created"
    d2 = client.get(f"{API}/orders/{items['HD-SAMPLE-0002']['id']}", headers=h).json()
    assert d2["damage_cases"][0]["reference"].startswith("HD-CASE-")
