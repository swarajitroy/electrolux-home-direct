"""FR-013 work handler: evidence_processing verifies stored evidence objects and records the result."""
from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.models.fulfilment import FulfilmentEvidence
from app.models.platform import WorkItem
from app.services.audit_service import AuditService
from app.workers import registry


def on_evidence_processing(db: Session, item: WorkItem) -> None:
    from app.routers.evidence import get_evidence_storage

    evidence = db.get(FulfilmentEvidence, uuid.UUID(str(item.payload_json["evidence_id"])))
    if evidence is None:
        return
    storage = get_evidence_storage()
    refs = [*evidence.photo_references_json.get("references", []), evidence.signature_reference]
    missing = [r for r in refs if storage.head(str(r)) is None]
    AuditService(db).record(
        action="evidence.processed", entity_type="fulfilment_evidence", entity_id=evidence.id,
        outcome="failure" if missing else "success", correlation_id=f"work-{item.id}", actor_role="system",
        severity="warning" if missing else "info", details={"objects": len(refs), "missing": len(missing)},
    )
    db.commit()


def register() -> None:
    registry.register_work_handler("evidence_processing", on_evidence_processing)
