"""FulfilmentService: versioned, data-minimised job sheet and its delivery to the partner (FR-008)."""
from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.adapters import call_with_retry
from app.adapters.tms_job import JobSheetRejected, TmsJobAdapter
from app.core.errors import NotFoundError, PermissionDeniedError
from app.models.fulfilment import JobSheetVersion
from app.models.user import User
from app.repositories.job_sheet_repository import JobSheetRepository
from app.schemas.job_sheet import JobSheetHistoryEntry, JobSheetResponse, JobSheetVersionOut
from app.services.audit_service import AuditService
from app.services.outbox_service import OutboxService
from app.services.work_queue_service import WorkQueueService

STAFF_ROLES = ("crew", "care", "admin")
ISSUABLE_FROM = ("created", "capacity_reserved")


class FulfilmentService:
    def __init__(self, db: Session, tms: TmsJobAdapter | None = None) -> None:
        self.db = db
        self.tms = tms
        self.repo = JobSheetRepository(db)
        self.audit = AuditService(db)

    # -- payload ---------------------------------------------------------------------------------
    def compose_payload(self, order_id: uuid.UUID) -> dict[str, Any]:
        """Minimum data for the crew: no customer name, email, phone or address."""
        order = self.repo.order(order_id)
        if order is None:
            raise NotFoundError("NOT_FOUND", "Order not found")
        lines = self.repo.lines(order_id)
        booking = self.repo.booking_window(order_id)
        fit = self.repo.fit_for_lines([ln.id for ln in lines])
        measurements: dict[str, Any] = dict(fit.measurements_json) if fit else {}
        first = lines[0] if lines else None
        return {
            "order_reference": order.reference,
            "job_type": "delivery",
            "appliance": (
                {"order_line_id": str(first.id), "sku": first.sku, "category": first.category} if first else {}
            ),
            "order_line_ids": [str(ln.id) for ln in lines],
            "window": (
                {"starts_at": booking[1].starts_at.isoformat(), "ends_at": booking[1].ends_at.isoformat()}
                if booking
                else {}
            ),
            "services": {
                "installation": bool(booking[0].installation_requested) if booking else False,
                "haul_away": bool(booking[0].haul_away_requested) if booking else False,
            },
            "fit": {
                "result": fit.result if fit else None,
                "cutout_mm": {
                    "width": measurements.get("cutout_width_mm"),
                    "height": measurements.get("cutout_height_mm"),
                    "depth": measurements.get("cutout_depth_mm"),
                },
            },
            "access": {
                "doorway_width_mm": measurements.get("doorway_width_mm"),
                "has_stairs": measurements.get("has_stairs", False),
                "has_lift": measurements.get("has_lift", False),
            },
        }

    # -- build / deliver -------------------------------------------------------------------------
    def build_job_sheet(self, order_id: uuid.UUID, correlation_id: str) -> JobSheetVersion:
        """Create the next version when the data changed (else return the latest) and queue its delivery."""
        payload = self.compose_payload(order_id)
        versions = self.repo.versions(order_id)
        if versions and versions[-1].payload_json == payload:
            return versions[-1]
        row = self.repo.add(
            JobSheetVersion(
                id=uuid.uuid4(), order_id=order_id, version=(versions[-1].version + 1) if versions else 1,
                payload_json=payload, status="ready",
            )
        )
        WorkQueueService(self.db).enqueue("job_sheet_delivery", {"job_sheet_version_id": str(row.id)})
        self.audit.record(
            action="job_sheet.version_created", entity_type="job_sheet_version", entity_id=row.id, outcome="success",
            correlation_id=correlation_id, details={"order_id": str(order_id), "version": row.version},
        )
        return row

    def request_job_sheet(self, order_id: uuid.UUID, correlation_id: str) -> None:
        """Publish job_sheet.requested; called when an order is created or its booking / fit data changes."""
        OutboxService(self.db).publish(
            aggregate_type="order", aggregate_id=order_id, event_type="job_sheet.requested",
            payload={"order_id": str(order_id)}, correlation_id=correlation_id,
        )

    def deliver(self, version_id: uuid.UUID, correlation_id: str) -> JobSheetVersion:
        """Send one version to the partner. A rejection is final (failed); a timeout raises for retry."""
        row = self.repo.version(version_id)
        if row is None:
            raise NotFoundError("NOT_FOUND", "Job sheet version not found")
        if row.status == "sent":
            return row
        order = self.repo.order(row.order_id)
        if order is None or self.tms is None:
            raise NotFoundError("NOT_FOUND", "Order not found")
        try:
            tms = self.tms
            call_with_retry(lambda: tms.send_job_sheet(order.reference, row.version, dict(row.payload_json), correlation_id))
        except JobSheetRejected as exc:
            row.status = "failed"
            self.audit.record(
                action="job_sheet.rejected", entity_type="job_sheet_version", entity_id=row.id, outcome="failure",
                severity="warning", correlation_id=correlation_id, details={"order_id": str(order.id), "reason": str(exc)},
            )
            self.db.flush()
            return row
        row.status = "sent"
        if order.status in ISSUABLE_FROM:
            order.status = "job_sheet_issued"
        self.audit.record(
            action="job_sheet.sent", entity_type="job_sheet_version", entity_id=row.id, outcome="success",
            correlation_id=correlation_id, details={"order_id": str(order.id), "version": row.version},
        )
        self.db.flush()
        return row

    # -- read ------------------------------------------------------------------------------------
    def read(self, order_id: uuid.UUID, user: User) -> JobSheetResponse:
        order = self.repo.order(order_id)
        if order is None:
            raise NotFoundError("NOT_FOUND", "Order not found")
        staff = user.role in STAFF_ROLES
        if not staff and order.customer_id != user.id:
            raise PermissionDeniedError("FORBIDDEN", "Order belongs to another customer")
        versions = self.repo.versions(order_id)
        history: list[JobSheetHistoryEntry] = []
        previous: dict[str, Any] = {}
        for v in versions:
            changed = sorted(k for k in set(v.payload_json) | set(previous) if v.payload_json.get(k) != previous.get(k))
            history.append(
                JobSheetHistoryEntry(version=v.version, status=v.status, created_at=v.created_at, changed_fields=changed)
            )
            previous = dict(v.payload_json)
        latest = versions[-1] if versions else None
        return JobSheetResponse(
            order_id=order.id,
            order_reference=order.reference,
            order_line_ids=[ln.id for ln in self.repo.lines(order_id)],
            order_status=order.status,
            current_version=latest.version if latest else None,
            current_status=latest.status if latest else None,
            versions=[
                JobSheetVersionOut(
                    id=v.id, version=v.version, status=v.status, created_at=v.created_at,
                    payload=dict(v.payload_json) if staff else None,
                )
                for v in versions
            ],
            history=history if staff else [],
        )
