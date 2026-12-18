from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.commerce import CapacityWindow, DeliveryBooking, NotificationDelivery, Order


class NotificationRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def order(self, order_id: uuid.UUID) -> Order | None:
        return self.db.get(Order, order_id)

    def window_for_order(self, order_id: uuid.UUID) -> CapacityWindow | None:
        booking = self.db.scalars(
            select(DeliveryBooking).where(DeliveryBooking.order_id == order_id, DeliveryBooking.status != "failed")
            .order_by(DeliveryBooking.created_at.desc())
        ).first()
        return self.db.get(CapacityWindow, booking.window_id) if booking is not None else None

    def for_work_item(self, work_item_id: uuid.UUID) -> NotificationDelivery | None:
        return self.db.scalars(select(NotificationDelivery).where(NotificationDelivery.work_item_id == work_item_id)).first()

    def for_order(self, order_id: uuid.UUID) -> list[NotificationDelivery]:
        return list(self.db.scalars(
            select(NotificationDelivery)
            .where(NotificationDelivery.order_id == order_id)
            .order_by(NotificationDelivery.created_at)
        ))
