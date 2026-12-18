"""Worker handler: capacity.reserved -> build the job sheet version, which enqueues job_sheet_delivery."""
from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.models.platform import OutboxEvent
from app.workers import registry


def on_capacity_reserved(db: Session, event: OutboxEvent) -> None:
    from app.routers.job_sheets import get_tms_job_adapter
    from app.services.fulfilment_service import FulfilmentService

    order_id = uuid.UUID(str(event.payload_json["order_id"]))
    FulfilmentService(db, get_tms_job_adapter()).build_job_sheet(order_id, event.correlation_id)
    db.commit()


def register() -> None:
    registry.register_event_handler("capacity.reserved", on_capacity_reserved)
