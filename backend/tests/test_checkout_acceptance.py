"""FR-004 acceptance: the quote is server-computed, floor-protected, and holds the chosen slot."""
from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.stubs.erp_stub import ErpStub
from app.adapters.stubs.pim_stub import DEFAULT_PRODUCTS, PimStub
from app.main import app
from app.models.commerce import CapacityHold, CapacityWindow
from app.routers.capacity import _tms
from app.routers.catalogue import get_erp_adapter, get_pim_adapter

URL = "/api/v1/checkout/quotes"


def _body(db: Session) -> dict[str, object]:
    size = next(p.size_class for p in DEFAULT_PRODUCTS if p.sku == "FRIDGE-FF-600")
    w = db.scalars(select(CapacityWindow).where(CapacityWindow.size_class == size).order_by(CapacityWindow.starts_at)).first()
    assert w is not None
    return {"postcode": "HD1 1AA", "sku": "FRIDGE-FF-600", "window_id": str(w.id), "services": {"installation": True}}


def test_total_is_sum_of_server_amounts_and_hold_exists(client: TestClient, auth_headers, seeded: Session) -> None:  # type: ignore[no-untyped-def]
    app.dependency_overrides[get_pim_adapter] = lambda: PimStub()
    app.dependency_overrides[get_erp_adapter] = lambda: ErpStub()
    _tms.holds.clear()
    r = client.post(URL, json=_body(seeded), headers=auth_headers("daniel@homedirect.test"))
    assert r.status_code == 201, r.text
    a = r.json()["amounts"]
    assert a["total_minor"] == a["appliance_minor"] + a["installation_minor"] + a["haul_away_minor"] + a["delivery_fee_minor"]
    hold = seeded.scalars(select(CapacityHold)).one()
    assert hold.status == "held" and hold.partner_reference in _tms.holds


def test_below_floor_returns_409_and_no_hold(client: TestClient, auth_headers, seeded: Session) -> None:  # type: ignore[no-untyped-def]
    cheap = [p.__class__(**{**p.__dict__, "price_minor": p.price_minor - 1}) for p in DEFAULT_PRODUCTS]
    app.dependency_overrides[get_pim_adapter] = lambda: PimStub(cheap)
    app.dependency_overrides[get_erp_adapter] = lambda: ErpStub()
    r = client.post(URL, json=_body(seeded), headers=auth_headers("daniel@homedirect.test"))
    assert r.status_code == 409
    assert seeded.scalars(select(CapacityHold)).first() is None


def test_full_window_returns_capacity_unavailable(client: TestClient, auth_headers, seeded: Session) -> None:  # type: ignore[no-untyped-def]
    app.dependency_overrides[get_pim_adapter] = lambda: PimStub()
    app.dependency_overrides[get_erp_adapter] = lambda: ErpStub()
    body = _body(seeded)
    w = seeded.get(CapacityWindow, __import__("uuid").UUID(str(body["window_id"])))
    assert w is not None
    w.remaining_capacity = 0
    seeded.commit()
    r = client.post(URL, json=body, headers=auth_headers("daniel@homedirect.test"))
    assert r.status_code == 409 and r.json()["detail"] == "CAPACITY_UNAVAILABLE"
