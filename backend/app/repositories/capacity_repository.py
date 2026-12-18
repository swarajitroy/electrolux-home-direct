"""capacity_window reads: one query, no business decisions."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.commerce import CapacityWindow


class CapacityRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def bookable_windows(self, zone: str, size_class: str, after: datetime, limit: int) -> list[CapacityWindow]:
        stmt = (
            select(CapacityWindow)
            .where(
                CapacityWindow.postcode_zone == zone,
                CapacityWindow.size_class == size_class,
                CapacityWindow.starts_at > after,
                CapacityWindow.remaining_capacity > 0,
            )
            .order_by(CapacityWindow.starts_at)
            .limit(limit)
        )
        return list(self.db.scalars(stmt))
