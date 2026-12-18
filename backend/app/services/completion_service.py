"""FR-014: delivery evidence completes the order. Emits order.delivered and queues the delivered message.

The message is status text only. It makes no claim beyond what the evidence recorded, and carries no crew details.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.timeutil import ensure_utc
from app.models.commerce import CapacityWindow, DeliveryBooking, Order, OrderLine
from app.models.fulfilment import Asset, FulfilmentEvidence
from app.models.platform import OutboxEvent
from app.services.notification_service import NotificationService
from app.services.outbox_service import OutboxService

COLLECTION_STATUSES = ("collected", "declined", "exceptioned", "not_requested")


def latest_evidence(db: Session, order_id: uuid.UUID) -> FulfilmentEvidence | None:
    return db.scalars(
        select(FulfilmentEvidence).where(FulfilmentEvidence.order_id == order_id)
        .order_by(FulfilmentEvidence.occurred_at.desc())
    ).first()


def delivered_at(db: Session, order: Order) -> datetime:
    """Evidence time, else the booked window end, else the last order update."""
    ev = latest_evidence(db, order.id)
    if ev is not None:
        return ensure_utc(ev.occurred_at)
    booking = db.scalars(
        select(DeliveryBooking).where(DeliveryBooking.order_id == order.id, DeliveryBooking.status != "failed")
        .order_by(DeliveryBooking.created_at.desc())
    ).first()
    window = db.get(CapacityWindow, booking.window_id) if booking is not None else None
    return ensure_utc(window.ends_at if window is not None else order.updated_at)


class CompletionService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def complete(self, order_id: uuid.UUID, correlation_id: str) -> OutboxEvent | None:
        """Idempotent: one order.delivered event and one delivered notification per order."""
        order = self.db.get(Order, order_id)
        if order is None:
            return None
        existing = self.db.scalars(
            select(OutboxEvent).where(OutboxEvent.event_type == "order.delivered", OutboxEvent.aggregate_id == str(order.id))
        ).first()
        if existing is not None:
            return None
        ev = latest_evidence(self.db, order.id)
        collection = ev.collection_status if ev is not None else "not_requested"
        line = self.db.scalars(select(OrderLine).where(OrderLine.order_id == order.id)).first()
        asset = self.db.scalars(select(Asset).where(Asset.order_line_id == line.id)).first() if line is not None else None
        event = OutboxService(self.db).publish(
            aggregate_type="orders", aggregate_id=order.id, event_type="order.delivered",
            payload={
                "order_id": str(order.id), "order_reference": order.reference,
                "asset_id": str(asset.id) if asset is not None else None,
                "asset_serial": asset.serial_number if asset is not None else None,
                "collection_status": collection,
            },
            correlation_id=correlation_id,
        )
        NotificationService.enqueue(self.db, order.id, "delivered", correlation_id, collection_status=collection)
        return event
