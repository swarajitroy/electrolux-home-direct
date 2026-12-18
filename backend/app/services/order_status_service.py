"""FR-014 read: delivered state, collection, asset, payment and messages for one order."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, PermissionDeniedError
from app.core.timeutil import ensure_utc
from app.models.commerce import NotificationDelivery, Order, OrderLine
from app.models.fulfilment import Asset
from app.models.user import User
from app.schemas.order_status import AssetSummary, CollectionStatus, MessageItem, OrderStatusResponse
from app.services.completion_service import delivered_at, latest_evidence
from app.services.notification_service import COLLECTION_WORDING

READ_ROLES = ("care", "crew", "admin")
PAYMENT_LABELS = {
    "captured": "Paid",
    "capture_failed": "Payment problem",
    "authorization_failed": "Payment problem",
}
DELIVERED_STATES = ("delivered",)


class OrderStatusService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def read(self, order_id: uuid.UUID, user: User) -> OrderStatusResponse:
        order = self.db.get(Order, order_id)
        if order is None:
            raise NotFoundError("NOT_FOUND", "Order not found")
        if user.role not in READ_ROLES and order.customer_id != user.id:
            raise PermissionDeniedError("FORBIDDEN", "Not allowed to view this order")
        delivered = order.status in DELIVERED_STATES
        ev = latest_evidence(self.db, order.id) if delivered else None
        collection = (
            CollectionStatus(status=ev.collection_status, label=COLLECTION_WORDING[ev.collection_status])
            if ev is not None else None
        )
        line = self.db.scalars(select(OrderLine).where(OrderLine.order_id == order.id)).first()
        asset = self.db.scalars(select(Asset).where(Asset.order_line_id == line.id)).first() if line is not None else None
        rows = list(self.db.scalars(
            select(NotificationDelivery)
            .where(NotificationDelivery.order_id == order.id)
            .order_by(NotificationDelivery.created_at)
        ))
        messages = [
            MessageItem(
                kind=m.kind, channel=m.channel, status=m.status, body=m.body or "",
                sent_at=ensure_utc(m.updated_at) if m.status == "sent" else None,
            )
            for m in rows
        ]
        label = PAYMENT_LABELS.get(order.payment_status, "Payment due")
        attention = (
            label == "Payment problem"
            or (asset is not None and asset.registration_status == "registration_failed")
            or (collection is not None and collection.status == "exceptioned")
            or any(m.status in ("failed", "retryable_failure") for m in rows)
        )
        return OrderStatusResponse(
            order_id=order.id, order_reference=order.reference, order_status=order.status,
            delivered_at=delivered_at(self.db, order) if delivered else None, collection=collection,
            asset=AssetSummary(
                asset_id=asset.id, serial_number=asset.serial_number, registration_status=asset.registration_status
            ) if asset is not None else None,
            payment_status=order.payment_status, payment_label=label, messages=messages, needs_attention=attention,
        )
