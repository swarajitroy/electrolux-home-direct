"""Payment endpoints: authorise (FR-005) and capture (FR-011)."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Header, Response
from sqlalchemy.orm import Session

from app.adapters.psp import PspAdapter
from app.adapters.stubs.sandbox_psp import SandboxPspAdapter
from app.core.deps import get_correlation_id, require_roles
from app.database import get_db
from app.models.user import User
from app.schemas.payment import PaymentAuthorizationRequest, PaymentCaptureRequest, PaymentResponse
from app.services.payment_service import PaymentService

router = APIRouter(prefix="/payments", tags=["payments"])

_psp = SandboxPspAdapter()


def get_psp_adapter() -> PspAdapter:
    return _psp


@router.post("/authorizations", response_model=PaymentResponse, status_code=201)
def authorize_payment(
    body: PaymentAuthorizationRequest,
    response: Response,
    idempotency_key: str = Header(default="", alias="Idempotency-Key"),
    user: User = Depends(require_roles("customer")),
    db: Session = Depends(get_db),
    psp: PspAdapter = Depends(get_psp_adapter),
    correlation_id: str = Depends(get_correlation_id),
) -> PaymentResponse:
    status, result = PaymentService(db, psp).authorize(body, user, idempotency_key, correlation_id)
    db.commit()
    response.status_code = status
    return result


@router.post("/{payment_id}/capture", response_model=PaymentResponse)
def capture_payment(
    payment_id: uuid.UUID,
    body: PaymentCaptureRequest | None = None,
    user: User = Depends(require_roles("system", "admin")),
    db: Session = Depends(get_db),
    psp: PspAdapter = Depends(get_psp_adapter),
    correlation_id: str = Depends(get_correlation_id),
) -> PaymentResponse:
    result = PaymentService(db, psp).capture(
        payment_id, correlation_id, event=body.event if body else None, actor=user
    )
    db.commit()
    return result
