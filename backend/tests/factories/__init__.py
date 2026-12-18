"""Model factories used by every later task. Each takes the Session and keyword overrides, flushes, returns the row."""
from __future__ import annotations

import itertools
import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.core.timeutil import utcnow
from app.models.commerce import (
    CapacityHold,
    CapacityWindow,
    CheckoutQuote,
    FitCheck,
    Order,
    OrderLine,
    PaymentAttempt,
)
from app.models.fulfilment import Asset, CaseEvidence, PostPurchaseCase
from app.models.user import User

_seq = itertools.count(1)
PASSWORD_HASH = "!"  # factories never log in; use the seed personas for authenticated flows


def _n() -> int:
    return next(_seq)


def make_user(db: Session, **kw: Any) -> User:
    n = _n()
    data: dict[str, Any] = dict(
        email=f"user{n}@homedirect.test", hashed_password=PASSWORD_HASH, role="customer",
        display_name=f"Test User {n}", is_active=True,
    )
    data.update(kw)
    row = User(**data)
    db.add(row)
    db.flush()
    return row


def make_order(db: Session, customer: User | None = None, **kw: Any) -> Order:
    customer = customer or make_user(db)
    n = _n()
    data: dict[str, Any] = dict(
        reference=f"HD-SAMPLE-{n:04d}-T", customer_id=customer.id, status="created", market="SAMPLE",
        total_minor=100000, currency="EUR", payment_status="authorized",
    )
    data.update(kw)
    row = Order(**data)
    db.add(row)
    db.flush()
    return row


def make_order_line(db: Session, order: Order | None = None, **kw: Any) -> OrderLine:
    order = order or make_order(db)
    data: dict[str, Any] = dict(order_id=order.id, sku=f"SKU-{_n():04d}", category="laundry", price_minor=90000)
    data.update(kw)
    row = OrderLine(**data)
    db.add(row)
    db.flush()
    return row


def make_window(db: Session, **kw: Any) -> CapacityWindow:
    start = utcnow().replace(minute=0, second=0, microsecond=0) + timedelta(days=1)
    data: dict[str, Any] = dict(
        postcode_zone="ZONE-A", size_class="large", starts_at=start, ends_at=start + timedelta(hours=2),
        remaining_capacity=3,
    )
    data.update(kw)
    row = CapacityWindow(**data)
    db.add(row)
    db.flush()
    return row


def make_fit_check(db: Session, customer: User | None = None, **kw: Any) -> FitCheck:
    customer = customer or make_user(db)
    data: dict[str, Any] = dict(
        sku="SKU-0001", customer_id=customer.id, method="manual",
        measurements_json={"width_mm": 600}, result="fits",
    )
    data.update(kw)
    row = FitCheck(**data)
    db.add(row)
    db.flush()
    return row


def make_quote(db: Session, customer: User | None = None, window: CapacityWindow | None = None, **kw: Any) -> CheckoutQuote:
    customer = customer or make_user(db)
    window = window or make_window(db)
    data: dict[str, Any] = dict(
        customer_id=customer.id, market="SAMPLE", sku="SKU-0001", window_id=window.id,
        services_json={"installation": True, "haul_away": True}, subtotal_minor=100000, total_minor=100000,
        currency="EUR", price_floor_minor=80000, guardrail_version="sample-1", status="quoted",
        expires_at=utcnow() + timedelta(minutes=15),
    )
    data.update(kw)
    row = CheckoutQuote(**data)
    db.add(row)
    db.flush()
    return row


def make_hold(db: Session, quote: CheckoutQuote | None = None, **kw: Any) -> CapacityHold:
    quote = quote or make_quote(db)
    data: dict[str, Any] = dict(
        checkout_quote_id=quote.id, customer_id=quote.customer_id, window_id=quote.window_id,
        partner_reference=f"HOLD-{uuid.uuid4().hex[:10]}", status="held", expires_at=utcnow() + timedelta(minutes=15),
    )
    data.update(kw)
    row = CapacityHold(**data)
    db.add(row)
    db.flush()
    return row


def make_payment(db: Session, order: Order | None = None, **kw: Any) -> PaymentAttempt:
    data: dict[str, Any] = dict(
        order_id=order.id if order else None, provider_reference=f"PSP-{uuid.uuid4().hex[:12]}",
        status="authorized", amount_minor=100000, currency="EUR", capture_event="delivery",
    )
    data.update(kw)
    row = PaymentAttempt(**data)
    db.add(row)
    db.flush()
    return row


def make_case(db: Session, line: OrderLine | None = None, **kw: Any) -> PostPurchaseCase:
    line = line or make_order_line(db)
    data: dict[str, Any] = dict(
        reference=f"HD-CASE-{_n():04d}", order_line_id=line.id, case_type="damage", reason="damaged",
        status="submitted", channel="web",
    )
    data.update(kw)
    row = PostPurchaseCase(**data)
    db.add(row)
    db.flush()
    return row


def make_case_evidence(db: Session, case: PostPurchaseCase | None = None, **kw: Any) -> CaseEvidence:
    case = case or make_case(db)
    data: dict[str, Any] = dict(case_id=case.id, object_reference=f"evidence/{uuid.uuid4().hex}.jpg", media_type="image/jpeg")
    data.update(kw)
    row = CaseEvidence(**data)
    db.add(row)
    db.flush()
    return row


def make_asset(db: Session, line: OrderLine | None = None, customer: User | None = None, **kw: Any) -> Asset:
    line = line or make_order_line(db)
    if customer is None:
        order = db.get(Order, line.order_id)
        assert order is not None
        cid = order.customer_id
    else:
        cid = customer.id
    data: dict[str, Any] = dict(
        order_line_id=line.id, customer_id=cid, serial_number=f"SN-{uuid.uuid4().hex[:10]}",
        product_sku=line.sku, registration_source="d2c", registration_status="registered",
    )
    data.update(kw)
    row = Asset(**data)
    db.add(row)
    db.flush()
    return row
