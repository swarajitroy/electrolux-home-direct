"""FR-004 over HTTP and the worker: roles, validation, expiry through the runner."""
from __future__ import annotations

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.stubs.erp_stub import ErpStub
from app.adapters.stubs.pim_stub import DEFAULT_PRODUCTS, PimStub
from app.core.timeutil import utcnow
from app.main import app
from app.models.commerce import CapacityHold, CapacityWindow, CheckoutQuote
from app.routers.capacity import _tms
from app.routers.catalogue import get_erp_adapter, get_pim_adapter
from app.workers.runner import run_once

URL = "/api/v1/checkout/quotes"


def _window(db: Session) -> CapacityWindow:
    size = next(p.size_class for p in DEFAULT_PRODUCTS if p.sku == "FRIDGE-FF-600")
    w = db.scalars(select(CapacityWindow).where(CapacityWindow.size_class == size).order_by(CapacityWindow.starts_at)).first()
    assert w is not None
    return w


def _body(db: Session, **extra: object) -> dict[str, object]:
    return {"postcode": "HD1 1AA", "sku": "FRIDGE-FF-600", "window_id": str(_window(db).id), **extra}


def _stubs() -> None:
    app.dependency_overrides[get_pim_adapter] = lambda: PimStub()
    app.dependency_overrides[get_erp_adapter] = lambda: ErpStub()
    _tms.holds.clear()
    _tms.refuse_holds = False


def test_roles(client: TestClient, auth_headers, seeded: Session) -> None:  # type: ignore[no-untyped-def]
    _stubs()
    assert client.post(URL, json=_body(seeded)).status_code == 401
    assert client.post(URL, json=_body(seeded), headers=auth_headers("sara.care@homedirect.test")).status_code == 403
    assert client.post(URL, json=_body(seeded), headers=auth_headers("crew.lead@homedirect.test")).status_code == 403


def test_client_cannot_set_prices(client: TestClient, auth_headers, seeded: Session) -> None:  # type: ignore[no-untyped-def]
    _stubs()
    h = auth_headers("daniel@homedirect.test")
    assert client.post(URL, json=_body(seeded, total_minor=1), headers=h).status_code == 422


def test_create_quote_shape_and_requote(client: TestClient, auth_headers, seeded: Session) -> None:  # type: ignore[no-untyped-def]
    _stubs()
    h = auth_headers("daniel@homedirect.test")
    r = client.post(URL, json=_body(seeded, services={"installation": True, "haul_away": True}), headers=h)
    assert r.status_code == 201, r.text
    body = r.json()
    for key in ("id", "amounts", "guardrail_version", "fee_explanation", "expires_at", "held_until", "status"):
        assert key in body
    assert set(body["fee_explanation"]) == {"rule_name", "version", "text"}
    r2 = client.post(URL, json=_body(seeded), headers=h)
    assert r2.status_code == 201 and r2.json()["superseded_quote_ids"] == [body["id"]]
    assert len(_tms.holds) == 1


def test_unknown_window_404_and_wrong_zone_409(client: TestClient, auth_headers, seeded: Session) -> None:  # type: ignore[no-untyped-def]
    _stubs()
    h = auth_headers("daniel@homedirect.test")
    bad = _body(seeded, window_id="00000000-0000-0000-0000-000000000009")
    assert client.post(URL, json=bad, headers=h).status_code == 404
    assert client.post(URL, json=_body(seeded, postcode="ZZ9 9ZZ"), headers=h).status_code == 409


def test_worker_expires_abandoned_hold(client: TestClient, auth_headers, seeded: Session) -> None:  # type: ignore[no-untyped-def]
    _stubs()
    h = auth_headers("daniel@homedirect.test")
    quote_id = client.post(URL, json=_body(seeded), headers=h).json()["id"]
    hold = seeded.scalars(select(CapacityHold)).one()
    hold.expires_at = utcnow() - timedelta(minutes=1)
    seeded.commit()
    stats = run_once(seeded)
    assert stats["events"] >= 1
    seeded.refresh(hold)
    assert hold.status == "expired" and not _tms.holds
    quote = seeded.scalars(select(CheckoutQuote).where(CheckoutQuote.status == "expired")).one()
    assert str(quote.id) == quote_id
