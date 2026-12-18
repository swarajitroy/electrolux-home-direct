from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Header, Response
from sqlalchemy.orm import Session

from app.adapters.evidence_storage import EvidenceStorageAdapter
from app.adapters.pim import PimAdapter
from app.core.deps import get_correlation_id, require_roles
from app.database import get_db
from app.models.user import User
from app.routers.catalogue import get_pim_adapter
from app.routers.evidence import get_evidence_storage
from app.schemas.damage_case import DamageCaseRequest, DamageCaseResponse
from app.services.case_intake_service import CaseIntakeService

router = APIRouter(prefix="/damage-cases", tags=["damage-cases"])
_actors = require_roles("customer", "care", "admin")


@router.post("", response_model=DamageCaseResponse, status_code=201)
def submit_damage_case(
    body: DamageCaseRequest,
    response: Response,
    idempotency_key: str = Header(default="", alias="Idempotency-Key"),
    user: User = Depends(_actors),
    db: Session = Depends(get_db),
    storage: EvidenceStorageAdapter = Depends(get_evidence_storage),
    pim: PimAdapter = Depends(get_pim_adapter),
    correlation_id: str = Depends(get_correlation_id),
) -> DamageCaseResponse:
    status, result = CaseIntakeService(db, storage, pim).submit(body, user, idempotency_key, correlation_id)
    db.commit()
    response.status_code = status
    return result


@router.get("/{case_id}", response_model=DamageCaseResponse)
def get_damage_case(
    case_id: uuid.UUID,
    user: User = Depends(_actors),
    db: Session = Depends(get_db),
    storage: EvidenceStorageAdapter = Depends(get_evidence_storage),
    pim: PimAdapter = Depends(get_pim_adapter),
    correlation_id: str = Depends(get_correlation_id),
) -> DamageCaseResponse:
    result = CaseIntakeService(db, storage, pim).get(case_id, user, correlation_id)
    db.commit()
    return result
