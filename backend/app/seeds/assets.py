"""Assets for sample orders (ORDER 70). No-op for any order that does not exist yet; idempotent."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.commerce import Order, OrderLine
from app.models.fulfilment import Asset

ORDER = 70
# order reference, serial, registration status
SAMPLES = (
    ("HD-SAMPLE-0002", "SAMPLE-SN-4402", "registered"),
    ("HD-SAMPLE-0004", "SAMPLE-SN-4403", "registration_pending"),
)


def seed(db: Session) -> None:
    for ref, serial, status in SAMPLES:
        order = db.scalars(select(Order).where(Order.reference == ref)).first()
        if order is None:
            continue
        line = db.scalars(select(OrderLine).where(OrderLine.order_id == order.id)).first()
        if line is None:
            continue
        if line.serial_number != serial:
            line.serial_number = serial
        if db.scalars(select(Asset.id).where(Asset.order_line_id == line.id)).first() is None:
            db.add(Asset(
                id=uuid.uuid4(), order_line_id=line.id, customer_id=order.customer_id, serial_number=serial,
                product_sku=line.sku, registration_source="d2c", registration_status=status,
            ))
    db.flush()
