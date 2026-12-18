"""FR-014 event handler: delivery.evidence_recorded -> order.delivered + delivered notification."""
from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.models.platform import OutboxEvent
from app.workers import registry


def on_delivery_evidence_recorded(db: Session, event: OutboxEvent) -> None:
    from app.services.completion_service import CompletionService

    CompletionService(db).complete(uuid.UUID(str(event.payload_json["order_id"])), event.correlation_id)
    db.commit()


def register() -> None:
    registry.register_event_handler("delivery.evidence_recorded", on_delivery_evidence_recorded)
