from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.adapters.asset_registration import AssetRegistrationAdapter
from app.adapters.psp import PspAdapter
from app.adapters.stubs.asset_registration_stub import AssetRegistrationStub
from app.core.deps import get_correlation_id, require_roles
from app.database import get_db
from app.models.user import User
from app.routers.payments import get_psp_adapter
from app.schemas.dispatch import DispatchRequest, DispatchResponse
from app.services.dispatch_service import DispatchService

router = APIRouter(prefix="/orders", tags=["dispatch"])

_registry = AssetRegistrationStub()


def get_asset_registration_adapter() -> AssetRegistrationAdapter:
    return _registry


@router.post("/{order_id}/dispatch-scans", response_model=DispatchResponse, status_code=201)
def dispatch_scan(
    order_id: uuid.UUID,
    body: DispatchRequest,
    user: User = Depends(require_roles("crew")),
    db: Session = Depends(get_db),
    registry: AssetRegistrationAdapter = Depends(get_asset_registration_adapter),
    psp: PspAdapter = Depends(get_psp_adapter),
    correlation_id: str = Depends(get_correlation_id),
) -> DispatchResponse:
    return DispatchService(db, registry, psp).scan(order_id, body, user, correlation_id)
