"""FR-011 worker handlers: payment.capture_requested (queue the work) and payment_capture (capture at the PSP)."""
from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.models.platform import OutboxEvent, WorkItem
from app.services.work_queue_service import WorkQueueService
from app.workers import registry


def on_capture_requested(db: Session, event: OutboxEvent) -> None:
    WorkQueueService(db).enqueue(
        "payment_capture",
        {"payment_id": str(event.payload_json["payment_id"]), "event": str(event.payload_json.get("event", ""))},
    )
    db.commit()


def on_payment_capture(db: Session, item: WorkItem) -> None:
    from app.routers.payments import get_psp_adapter
    from app.services.payment_service import PaymentService

    payment_id = uuid.UUID(str(item.payload_json["payment_id"]))
    event = str(item.payload_json.get("event") or "") or None
    PaymentService(db, get_psp_adapter()).capture(payment_id, f"work-{item.id}", event=event)
    db.commit()


def register() -> None:
    registry.register_event_handler("payment.capture_requested", on_capture_requested)
    registry.register_work_handler("payment_capture", on_payment_capture)
