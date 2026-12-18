from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import require_roles
from app.database import get_db
from app.models.user import User
from app.schemas.order_status import OrderStatusResponse
from app.services.order_status_service import OrderStatusService

router = APIRouter(prefix="/orders", tags=["orders"])
_actors = require_roles("customer", "care", "crew", "admin")


@router.get("/{order_id}/status", response_model=OrderStatusResponse)
def get_order_status(
    order_id: uuid.UUID, user: User = Depends(_actors), db: Session = Depends(get_db)
) -> OrderStatusResponse:
    return OrderStatusService(db).read(order_id, user)
