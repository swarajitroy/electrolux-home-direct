"""delivery_booking / capacity_window persistence for reservations."""
from __future__ import annotations

import uuid

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.commerce import CapacityHold, CapacityWindow, DeliveryBooking


class BookingRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def for_order(self, order_id: uuid.UUID) -> DeliveryBooking | None:
        stmt = select(DeliveryBooking).where(DeliveryBooking.order_id == order_id).order_by(DeliveryBooking.created_at.desc())
        return self.db.scalars(stmt).first()

    def window(self, window_id: uuid.UUID) -> CapacityWindow | None:
        return self.db.get(CapacityWindow, window_id)

    def hold_for_quote(self, quote_id: uuid.UUID) -> CapacityHold | None:
        return self.db.scalars(select(CapacityHold).where(CapacityHold.checkout_quote_id == quote_id)).first()

    def decrement_capacity(self, window_id: uuid.UUID) -> bool:
        """Guarded decrement: False when no slot was left (zero rows updated)."""
        result = self.db.execute(
            update(CapacityWindow)
            .where(CapacityWindow.id == window_id, CapacityWindow.remaining_capacity > 0)
            .values(remaining_capacity=CapacityWindow.remaining_capacity - 1)
        )
        return bool(getattr(result, "rowcount", 0))
