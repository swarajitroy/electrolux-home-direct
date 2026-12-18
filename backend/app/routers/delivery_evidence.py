from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.adapters.evidence_storage import EvidenceStorageAdapter
from app.adapters.psp import PspAdapter
from app.core.deps import get_correlation_id, get_current_user, require_roles
from app.database import get_db
from app.models.user import User
from app.routers.evidence import get_evidence_storage
from app.routers.payments import get_psp_adapter
from app.schemas.delivery_evidence import DeliveryEvidenceRequest, DeliveryEvidenceResponse, EvidenceReadResponse
from app.services.evidence_recording_service import EvidenceRecordingService

router = APIRouter(prefix="/orders", tags=["delivery-evidence"])


@router.post("/{order_id}/delivery-evidence", response_model=DeliveryEvidenceResponse, status_code=201)
def record_delivery_evidence(
    order_id: uuid.UUID,
    body: DeliveryEvidenceRequest,
    user: User = Depends(require_roles("crew")),
    db: Session = Depends(get_db),
    storage: EvidenceStorageAdapter = Depends(get_evidence_storage),
    psp: PspAdapter = Depends(get_psp_adapter),
    correlation_id: str = Depends(get_correlation_id),
) -> DeliveryEvidenceResponse:
    return EvidenceRecordingService(db, storage, psp).record(order_id, body, user, correlation_id)


@router.get("/{order_id}/evidence", response_model=EvidenceReadResponse)
def read_delivery_evidence(
    order_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: EvidenceStorageAdapter = Depends(get_evidence_storage),
    psp: PspAdapter = Depends(get_psp_adapter),
) -> EvidenceReadResponse:
    return EvidenceRecordingService(db, storage, psp).read(order_id, user)
