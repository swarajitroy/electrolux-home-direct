"""FR-012: events enqueue notification_delivery work items; the work handler sends them."""
from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.models.platform import OutboxEvent, WorkItem
from app.workers import registry

_messaging = None


def get_messaging_adapter():
    global _messaging
    if _messaging is None:
        from app.adapters.stubs.messaging_stub import MessagingStub

        _messaging = MessagingStub()
    return _messaging


def _enqueue(kind: str):
    def handler(db: Session, event: OutboxEvent) -> None:
        from app.services.notification_service import NotificationService

        order_id = uuid.UUID(str(event.payload_json["order_id"]))
        NotificationService.enqueue(db, order_id, kind, event.correlation_id)
        db.commit()

    return handler


def on_notification_work(db: Session, item: WorkItem) -> None:
    from app.adapters.stubs.consent_stub import DbConsentStub
    from app.services.notification_service import NotificationService

    NotificationService(db, DbConsentStub(db), get_messaging_adapter()).deliver(item)


def register() -> None:
    registry.register_event_handler("capacity.reserved", _enqueue("reminder"))
    registry.register_event_handler("order.dispatched", _enqueue("eta"))
    registry.register_event_handler("delivery.delayed", _enqueue("delayed"))
    registry.register_work_handler("notification_delivery", on_notification_work)
