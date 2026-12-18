"""Worker handlers for FR-008: job_sheet.requested (build a version) and job_sheet_delivery (send it)."""
from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.models.platform import OutboxEvent, WorkItem
from app.workers import registry


def on_requested(db: Session, event: OutboxEvent) -> None:
    from app.routers.job_sheets import get_tms_job_adapter
    from app.services.fulfilment_service import FulfilmentService

    order_id = uuid.UUID(str(event.payload_json["order_id"]))
    FulfilmentService(db, get_tms_job_adapter()).build_job_sheet(order_id, event.correlation_id)
    db.commit()


def on_delivery(db: Session, item: WorkItem) -> None:
    from app.routers.job_sheets import get_tms_job_adapter
    from app.services.fulfilment_service import FulfilmentService

    version_id = uuid.UUID(str(item.payload_json["job_sheet_version_id"]))
    FulfilmentService(db, get_tms_job_adapter()).deliver(version_id, f"work-{item.id}")
    db.commit()


def register() -> None:
    registry.register_event_handler("job_sheet.requested", on_requested)
    registry.register_work_handler("job_sheet_delivery", on_delivery)
