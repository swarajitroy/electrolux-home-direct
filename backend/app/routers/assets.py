from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.adapters.service_management import ServiceManagementAdapter
from app.adapters.stubs.service_management_stub import ServiceManagementStub
from app.core.deps import get_correlation_id, require_roles
from app.database import get_db
from app.models.user import User
from app.routers.dispatch import get_asset_registration_adapter
from app.schemas.asset import AssetResponse
from app.services.asset_service import AssetService

router = APIRouter(prefix="/orders", tags=["assets"])

_service_mgmt = ServiceManagementStub()


def get_service_management_adapter() -> ServiceManagementAdapter:
    return _service_mgmt


@router.get("/{order_id}/asset", response_model=AssetResponse)
def get_asset(
    order_id: uuid.UUID,
    user: User = Depends(require_roles("customer", "care", "crew", "admin")),
    db: Session = Depends(get_db),
    sm: ServiceManagementAdapter = Depends(get_service_management_adapter),
    correlation_id: str = Depends(get_correlation_id),
) -> AssetResponse:
    return AssetService(db, get_asset_registration_adapter(), sm).read(order_id, user, correlation_id)
