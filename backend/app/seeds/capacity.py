"""Delivery capacity windows (ORDER 40). Keyed zone+size+start so reseeding the same day is a no-op.

Covered postcode: HD1 1AA (zone ZONE-HD1, see TmsCapacityStub). Uncovered: ZZ9 9ZZ.
The built_under size class deliberately has no windows (dishwasher shows "No delivery window is available").
"""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.timeutil import utcnow
from app.models.commerce import CapacityWindow

ORDER = 40

ZONE = "ZONE-HD1"
COVERED_POSTCODE = "HD1 1AA"
UNCOVERED_POSTCODE = "ZZ9 9ZZ"
SIZE_CLASSES = ("large", "compact")
# (days from seed day, start hour, end hour)
SLOTS = ((1, 10, 12), (1, 14, 16), (2, 10, 12))


def seed(db: Session) -> None:
    today = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    for size in SIZE_CLASSES:
        for day, start_h, end_h in SLOTS:
            starts = today + timedelta(days=day, hours=start_h)
            exists = db.scalars(
                select(CapacityWindow.id).where(
                    CapacityWindow.postcode_zone == ZONE,
                    CapacityWindow.size_class == size,
                    CapacityWindow.starts_at == starts,
                )
            ).first()
            if exists:
                continue
            db.add(
                CapacityWindow(
                    postcode_zone=ZONE,
                    size_class=size,
                    starts_at=starts,
                    ends_at=today + timedelta(days=day, hours=end_h),
                    remaining_capacity=5,
                )
            )
    db.flush()
