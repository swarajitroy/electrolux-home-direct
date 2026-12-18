"""FR-004 service level: itemisation, floor, hold lifecycle, re-quote."""
from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.stubs.erp_stub import ErpStub
from app.adapters.stubs.pim_stub import DEFAULT_PRODUCTS, PimStub
from app.adapters.stubs.tms_capacity_stub import TmsCapacityStub
from app.core.errors import AppError
from app.core.timeutil import utcnow
from app.models.commerce import CapacityHold, CapacityWindow, CheckoutQuote
from app.models.user import User
from app.schemas.checkout import CheckoutQuoteRequest, QuoteServices
from app.seeds.config_rules import SAMPLE_FEES_MINOR
from app.services.checkout_service import CheckoutCompositionService

SKU = "FRIDGE-FF-600"


def _setup(db: Session, pim: PimStub | None = None, tms: TmsCapacityStub | None = None):  # type: ignore[no-untyped-def]
    tms = tms or TmsCapacityStub()
    svc = CheckoutCompositionService(db, pim or PimStub(), ErpStub(), tms)
    user = db.scalar(select(User).where(User.email == "daniel@homedirect.test"))
    assert user is not None
    product = next(p for p in DEFAULT_PRODUCTS if p.sku == SKU)
    window = db.scalars(
        select(CapacityWindow).where(CapacityWindow.size_class == product.size_class).order_by(CapacityWindow.starts_at)
    ).first()
    assert window is not None
    return svc, user, window, tms, product


def _req(window: CapacityWindow, **services: bool) -> CheckoutQuoteRequest:
    return CheckoutQuoteRequest(postcode="HD1 1AA", sku=SKU, window_id=window.id, services=QuoteServices(**services))


def test_quote_itemisation_matches_configuration(seeded: Session) -> None:
    svc, user, window, _tms, product = _setup(seeded)
    q = svc.create_quote(_req(window, installation=True, haul_away=True), user, "c1")
    a = q.amounts
    assert a.appliance_minor == product.price_minor
    assert a.installation_minor == SAMPLE_FEES_MINOR["installation"]
    assert a.haul_away_minor == SAMPLE_FEES_MINOR["haul_away"]
    assert a.delivery_fee_minor == SAMPLE_FEES_MINOR["delivery"]
    assert a.total_minor == a.appliance_minor + a.installation_minor + a.haul_away_minor + a.delivery_fee_minor
    assert a.currency == product.currency
    assert q.fee_explanation.rule_name and q.fee_explanation.version and q.fee_explanation.text
    assert q.held_until == q.expires_at and q.expires_at > utcnow()
    row = seeded.get(CheckoutQuote, q.id)
    assert row is not None and row.total_minor == a.total_minor and row.status == "quoted"


def test_services_off_are_not_charged(seeded: Session) -> None:
    svc, user, window, *_ = _setup(seeded)
    q = svc.create_quote(_req(window), user, "c1")
    assert q.amounts.installation_minor == 0 and q.amounts.haul_away_minor == 0


def test_below_floor_is_409(seeded: Session) -> None:
    cheap = [p.__class__(**{**p.__dict__, "price_minor": p.price_minor - 1}) for p in DEFAULT_PRODUCTS]
    svc, user, window, *_ = _setup(seeded, pim=PimStub(cheap))
    with pytest.raises(AppError) as exc:
        svc.create_quote(_req(window), user, "c1")
    assert exc.value.status_code == 409
    assert seeded.scalars(select(CheckoutQuote)).first() is None


def test_hold_created_then_released_on_expiry(seeded: Session) -> None:
    svc, user, window, tms, _p = _setup(seeded)
    q = svc.create_quote(_req(window), user, "c1")
    hold = seeded.scalars(select(CapacityHold).where(CapacityHold.checkout_quote_id == q.id)).one()
    assert hold.status == "held" and hold.partner_reference in tms.holds
    hold.expires_at = utcnow() - timedelta(seconds=1)
    seeded.flush()
    assert svc.expire_due_holds("c2") == 1
    assert hold.status == "expired" and hold.partner_reference not in tms.holds
    row = seeded.get(CheckoutQuote, q.id)
    assert row is not None and row.status == "expired"


def test_requote_supersedes_and_releases_earlier_hold(seeded: Session) -> None:
    svc, user, window, tms, _p = _setup(seeded)
    first = svc.create_quote(_req(window), user, "c1")
    second = svc.create_quote(_req(window, installation=True), user, "c2")
    assert second.superseded_quote_ids == [first.id]
    old = seeded.get(CheckoutQuote, first.id)
    assert old is not None and old.status == "invalidated"
    holds = {h.checkout_quote_id: h for h in seeded.scalars(select(CapacityHold))}
    assert holds[first.id].status == "released" and holds[second.id].status == "held"
    assert list(tms.holds) == [holds[second.id].partner_reference]


def test_capacity_unavailable_when_partner_refuses_or_full(seeded: Session) -> None:
    tms = TmsCapacityStub()
    tms.refuse_holds = True
    svc, user, window, *_ = _setup(seeded, tms=tms)
    with pytest.raises(AppError) as exc:
        svc.create_quote(_req(window), user, "c1")
    assert exc.value.code == "CAPACITY_UNAVAILABLE"
    assert seeded.scalars(select(CheckoutQuote)).first() is None
    tms.refuse_holds = False
    window.remaining_capacity = 0
    seeded.flush()
    with pytest.raises(AppError) as exc2:
        svc.create_quote(_req(window), user, "c1")
    assert exc2.value.code == "CAPACITY_UNAVAILABLE"
