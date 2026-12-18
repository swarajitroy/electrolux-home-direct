"""Job sheet v1 and v2 for HD-SAMPLE-0001 (ORDER 60). No-op until a later seeder creates that order.

v1 is the first issue; v2 follows the fit check (fits with kit, cut-out 600x850x600, doorway 760 mm, no stairs).
"""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.commerce import Order, OrderLine
from app.models.fulfilment import JobSheetVersion

ORDER = 60
ORDER_REFERENCE = "HD-SAMPLE-0001"


def seed(db: Session) -> None:
    order = db.scalars(select(Order).where(Order.reference == ORDER_REFERENCE)).first()
    if order is None:
        return
    lines = list(db.scalars(select(OrderLine).where(OrderLine.order_id == order.id).order_by(OrderLine.created_at)))
    if not lines:
        return
    first = lines[0]
    base = {
        "order_reference": order.reference,
        "job_type": "delivery",
        "appliance": {"order_line_id": str(first.id), "sku": first.sku, "category": first.category},
        "order_line_ids": [str(ln.id) for ln in lines],
        "window": {},
        "services": {"installation": False, "haul_away": True},
    }
    v1 = {**base, "fit": {"result": None, "cutout_mm": {"width": None, "height": None, "depth": None}},
          "access": {"doorway_width_mm": None, "has_stairs": False, "has_lift": False}}
    v2 = {**base, "fit": {"result": "fits_with_kit", "cutout_mm": {"width": 600, "height": 850, "depth": 600}},
          "access": {"doorway_width_mm": 760, "has_stairs": False, "has_lift": False}}
    for number, payload in ((1, v1), (2, v2)):
        exists = db.scalars(
            select(JobSheetVersion.id).where(JobSheetVersion.order_id == order.id, JobSheetVersion.version == number)
        ).first()
        if exists is None:
            db.add(JobSheetVersion(id=uuid.uuid4(), order_id=order.id, version=number, payload_json=payload, status="sent"))
    db.flush()
