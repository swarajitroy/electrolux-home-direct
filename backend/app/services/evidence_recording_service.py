"""FR-013: proof of delivery (photos, signature) and old unit collection."""
from __future__ import annotations

import uuid

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.adapters.evidence_storage import EvidenceStorageAdapter
from app.adapters.psp import PspAdapter
from app.core.errors import ConflictError, NotFoundError, PermissionDeniedError
from app.core.timeutil import utcnow
from app.models.fulfilment import FulfilmentEvidence
from app.models.user import User
from app.repositories.fulfilment_evidence_repository import FulfilmentEvidenceRepository
from app.schemas.delivery_evidence import DeliveryEvidenceRequest, DeliveryEvidenceResponse, EvidenceReadResponse
from app.services.audit_service import AuditService
from app.services.outbox_service import OutboxService
from app.services.payment_service import PaymentCaptureTrigger
from app.services.work_queue_service import WorkQueueService

DELIVERY_EVENT = "delivery"
READ_ROLES = ("care", "crew", "admin")


class EvidenceRecordingService:
    def __init__(self, db: Session, storage: EvidenceStorageAdapter, psp: PspAdapter) -> None:
        self.db = db
        self.storage = storage
        self.psp = psp
        self.repo = FulfilmentEvidenceRepository(db)

    def _missing(self, req: DeliveryEvidenceRequest) -> list[str]:
        missing: list[str] = []
        refs = list(dict.fromkeys(req.photo_references))
        if not refs or any(self.storage.head(r) is None for r in refs):
            missing.append("photos")
        if not req.signature_reference or self.storage.head(req.signature_reference) is None:
            missing.append("signature")
        if req.haul_away_status is None:
            missing.append("haul_away_status")
        elif req.haul_away_status == "exceptioned" and not (req.haul_away_reason or "").strip():
            missing.append("haul_away_reason")
        return missing

    def record(
        self, order_id: uuid.UUID, req: DeliveryEvidenceRequest, user: User, correlation_id: str
    ) -> DeliveryEvidenceResponse:
        order = self.repo.order(order_id)
        if order is None:
            raise NotFoundError("NOT_FOUND", "Order not found")
        existing = self.repo.latest(order.id)
        if existing is not None and order.status == "delivered":
            return self._response(order, existing, capture=False, replay=True)
        if order.status != "dispatched":
            raise ConflictError("CONFLICT", "Order has not been dispatched")
        missing = self._missing(req)
        if missing:
            raise HTTPException(status_code=409, detail={"code": "EVIDENCE_INCOMPLETE", "missing": missing})

        assert req.signature_reference is not None and req.haul_away_status is not None
        refs = list(dict.fromkeys(req.photo_references))
        evidence = FulfilmentEvidence(
            id=uuid.uuid4(), order_id=order.id, photo_references_json={"references": refs},
            signature_reference=req.signature_reference, collection_status=req.haul_away_status, occurred_at=utcnow(),
        )
        self.db.add(evidence)
        order.status = "delivered"
        order.updated_at = utcnow()
        self.db.flush()
        audit = AuditService(self.db)
        audit.record(
            action="delivery.evidence_recorded", entity_type="orders", entity_id=order.id, outcome="success",
            correlation_id=correlation_id, actor=user,
            details={"photo_count": len(refs), "haul_away_status": req.haul_away_status},
        )
        outbox = OutboxService(self.db)
        outbox.publish(
            aggregate_type="orders", aggregate_id=order.id, event_type="delivery.evidence_recorded",
            payload={"order_id": str(order.id), "order_reference": order.reference, "evidence_id": str(evidence.id)},
            correlation_id=correlation_id,
        )
        exception = req.haul_away_status == "exceptioned"
        if exception:
            audit.record(
                action="delivery.exception", entity_type="orders", entity_id=order.id, outcome="success",
                correlation_id=correlation_id, actor=user, severity="warning",
                details={"reason": (req.haul_away_reason or "").strip(), "correction_path": "care_review"},
            )
            outbox.publish(
                aggregate_type="orders", aggregate_id=order.id, event_type="delivery_exception",
                payload={"order_id": str(order.id), "order_reference": order.reference, "correction_path": "care_review"},
                correlation_id=correlation_id,
            )
        WorkQueueService(self.db).enqueue("evidence_processing", {"evidence_id": str(evidence.id)})
        capture = PaymentCaptureTrigger(self.db, self.psp).request_capture_for_event(order.id, DELIVERY_EVENT, correlation_id)
        self.db.commit()
        return self._response(order, evidence, capture=capture, replay=False)

    def read(self, order_id: uuid.UUID, user: User) -> EvidenceReadResponse:
        order = self.repo.order(order_id)
        if order is None:
            raise NotFoundError("NOT_FOUND", "Order not found")
        if user.role not in READ_ROLES and order.customer_id != user.id:
            raise PermissionDeniedError("FORBIDDEN", "Not allowed to view this order")
        line = self.repo.line(order.id)
        asset = self.repo.asset_for_line(line.id) if line is not None else None
        serial = line.serial_number if line is not None else None
        ev = self.repo.latest(order.id)
        photos = len(ev.photo_references_json.get("references", [])) if ev else 0
        if asset is None:
            serial_status = "scanned" if serial else "not_scanned"
        else:
            serial_status = f"scanned:{asset.registration_status}"
        return EvidenceReadResponse(
            order_id=order.id, order_reference=order.reference, order_status=order.status,
            dispatch_serial_status=serial_status,
            serial_number=serial, photo_count=photos, signature_captured=bool(ev and ev.signature_reference),
            haul_away_status=ev.collection_status if ev else None,
            evidence_complete=bool(ev and photos >= 1 and ev.signature_reference),
            occurred_at=ev.occurred_at if ev else None,
        )

    @staticmethod
    def _response(order, ev: FulfilmentEvidence, capture: bool, replay: bool) -> DeliveryEvidenceResponse:
        return DeliveryEvidenceResponse(
            order_id=order.id, order_reference=order.reference, order_status=order.status, evidence_id=ev.id,
            photo_count=len(ev.photo_references_json.get("references", [])), signature_captured=True,
            haul_away_status=ev.collection_status, capture_requested=capture,
            delivery_exception=ev.collection_status == "exceptioned", idempotent_replay=replay,
        )
