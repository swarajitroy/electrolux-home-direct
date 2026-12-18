"""One submitted damage case on HD-SAMPLE-0002 for the care view (ORDER 90). No-op when the order is missing."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.commerce import Order, OrderLine
from app.models.fulfilment import PostPurchaseCase

ORDER = 90
SEED_CASE_REFERENCE = "HD-CASE-SEED0001"


def seed(db: Session) -> None:
    if db.scalar(select(PostPurchaseCase).where(PostPurchaseCase.reference == SEED_CASE_REFERENCE)):
        return
    order = db.scalar(select(Order).where(Order.reference == "HD-SAMPLE-0002"))
    if order is None:
        return
    line = db.scalars(select(OrderLine).where(OrderLine.order_id == order.id).order_by(OrderLine.created_at)).first()
    if line is None:
        return
    db.add(PostPurchaseCase(
        reference=SEED_CASE_REFERENCE, order_line_id=line.id, case_type="damage", reason="damaged",
        status="submitted", channel="care",
    ))
    db.flush()
