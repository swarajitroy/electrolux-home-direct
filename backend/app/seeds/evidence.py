"""Proof of delivery for sample orders (ORDER 80): complete for 0002, none for 0004 (awaiting evidence)."""
from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.timeutil import utcnow
from app.models.commerce import Order
from app.models.fulfilment import FulfilmentEvidence

ORDER = 80
REFERENCE = "HD-SAMPLE-0002"


def seed(db: Session) -> None:
    order = db.scalars(select(Order).where(Order.reference == REFERENCE)).first()
    if order is None:
        return
    if db.scalars(select(FulfilmentEvidence.id).where(FulfilmentEvidence.order_id == order.id)).first() is not None:
        return
    db.add(FulfilmentEvidence(
        id=uuid.uuid4(), order_id=order.id,
        photo_references_json={"references": ["ev-" + "a" * 32, "ev-" + "b" * 32]},
        signature_reference="ev-" + "c" * 32, collection_status="collected",
        occurred_at=utcnow() - timedelta(days=3),
    ))
    db.flush()
