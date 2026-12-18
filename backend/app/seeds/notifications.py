"""Sample notifications (ORDER 85): reminder + ETA for orders 0001 and 0002. Idempotent per order and kind."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.commerce import NotificationDelivery, Order
from app.repositories.notification_repository import NotificationRepository
from app.services.notification_service import render_body

ORDER = 85
REFERENCES = ("HD-SAMPLE-0001", "HD-SAMPLE-0002")
KINDS = ("reminder", "eta")


def seed(db: Session) -> None:
    repo = NotificationRepository(db)
    for ref in REFERENCES:
        order = db.scalars(select(Order).where(Order.reference == ref)).first()
        if order is None:
            continue
        window = repo.window_for_order(order.id)
        for kind in KINDS:
            exists = db.scalars(select(NotificationDelivery.id).where(
                NotificationDelivery.order_id == order.id, NotificationDelivery.kind == kind
            )).first()
            if exists is not None:
                continue
            db.add(NotificationDelivery(
                id=uuid.uuid4(), order_id=order.id, channel="sms", consent_decision="granted",
                provider_name="stub-messaging", provider_reference=f"MSG-SEED-{ref[-4:]}-{kind}", status="sent",
                attempt_count=1, correlation_id=f"seed-{ref}-{kind}", kind=kind,
                body=render_body(kind, order.reference, window.starts_at if window else None, window.ends_at if window else None),
            ))
    db.flush()
