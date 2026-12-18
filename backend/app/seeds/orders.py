"""Five sample orders for daniel (ORDER 50): lines, bookings and payment attempts. Idempotent by reference.

0001 job_sheet_issued, authorized, booking committed   0002 delivered, captured
0003 delivered long ago, capture_failed                0004 dispatched, authorized
0005 created, booking failed (no delivery promise)
"""
from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.timeutil import utcnow
from app.models.commerce import CapacityWindow, DeliveryBooking, Order, OrderLine, PaymentAttempt
from app.models.user import User
from app.seeds.capacity import ZONE

ORDER = 50
CUSTOMER_EMAIL = "daniel@homedirect.test"

# ruff: noqa: E501
# reference, status, payment_status, sku, category, price, days offset of window, booking, capture_event, serial
# fmt: off
SAMPLES = (
    ("HD-SAMPLE-0001", "job_sheet_issued", "authorized", "FRIDGE-FF-600", "fridge_freezer", 129900, 1, "committed", "delivery", None),
    ("HD-SAMPLE-0002", "delivered", "captured", "WASH-8KG-A", "washing_machine", 74900, -3, "committed", "delivery", "SAMPLE-SN-4402"),
    ("HD-SAMPLE-0003", "delivered", "capture_failed", "DRY-HP-8", "tumble_dryer", 69900, -90, "committed", "delivery", "SAMPLE-SN-0003"),
    ("HD-SAMPLE-0004", "dispatched", "authorized", "WASH-8KG-A", "washing_machine", 74900, 0, "committed", "delivery", None),
    ("HD-SAMPLE-0005", "created", "authorized", "FRIDGE-FF-600", "fridge_freezer", 129900, 2, "failed", "delivery", None),
)
# fmt: on


HISTORY_ZONE = "ZONE-HISTORY"  # past deliveries live apart so no live window search ever returns them


def _window(db: Session, day: int) -> CapacityWindow:
    zone, size = (ZONE, "large") if day > 0 else (HISTORY_ZONE, "archive")
    start = utcnow().replace(hour=10, minute=0, second=0, microsecond=0) + timedelta(days=day)
    row = db.scalars(select(CapacityWindow).where(
        CapacityWindow.postcode_zone == zone, CapacityWindow.size_class == size, CapacityWindow.starts_at == start
    )).first()
    if row is None:
        row = CapacityWindow(
            id=uuid.uuid4(), postcode_zone=zone, size_class=size, starts_at=start, ends_at=start + timedelta(hours=2),
            remaining_capacity=5 if day > 0 else 0,
        )
        db.add(row)
        db.flush()
    return row


def seed(db: Session) -> None:
    customer = db.scalars(select(User).where(User.email == CUSTOMER_EMAIL)).first()
    if customer is None:
        return
    settings = get_settings()
    now = utcnow()
    for ref, status, pay, sku, category, price, day, booking_status, capture_event, serial in SAMPLES:
        if db.scalars(select(Order.id).where(Order.reference == ref)).first():
            continue
        window = _window(db, day)
        created = window.starts_at - timedelta(days=2) if day <= 0 else now
        order = Order(
            id=uuid.uuid4(), reference=ref, customer_id=customer.id, status=status, market=settings.MARKET,
            total_minor=price, currency=settings.CURRENCY, payment_status=pay, created_at=created, updated_at=created,
        )
        db.add(order)
        db.flush()
        db.add(OrderLine(
            id=uuid.uuid4(), order_id=order.id, sku=sku, category=category, price_minor=price, serial_number=serial,
            created_at=created, updated_at=created,
        ))
        db.add(DeliveryBooking(
            id=uuid.uuid4(), order_id=order.id, window_id=window.id, status=booking_status,
            partner_reference=None if booking_status == "failed" else f"TMS-BKG-{ref}",
            installation_requested=False, haul_away_requested=True, created_at=created, updated_at=created,
        ))
        db.add(PaymentAttempt(
            id=uuid.uuid4(), order_id=order.id, provider_reference=f"PSP-{ref}", status=pay, amount_minor=price,
            currency=settings.CURRENCY, capture_event=capture_event, created_at=created, updated_at=created,
        ))
    db.flush()
