"""Orders: create (FR-006), reserve capacity (FR-007) and the scoped reads."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Header, Query, Response
from sqlalchemy.orm import Session

from app.adapters.pim import PimAdapter
from app.adapters.tms_capacity import TmsCapacityAdapter
from app.core.deps import get_correlation_id, require_roles
from app.database import get_db
from app.models.user import User
from app.routers.capacity import get_tms_adapter
from app.routers.catalogue import get_pim_adapter
from app.schemas.order import OrderCreateRequest, OrderDetail, OrderListResponse, ReservationResponse
from app.services.order_service import OrderCompositionService
from app.services.reservation_service import ReservationService

router = APIRouter(prefix="/orders", tags=["orders"])


@router.post("", response_model=OrderDetail, status_code=201)
def create_order(
    body: OrderCreateRequest,
    response: Response,
    idempotency_key: str = Header(default="", alias="Idempotency-Key"),
    user: User = Depends(require_roles("customer")),
    db: Session = Depends(get_db),
    pim: PimAdapter = Depends(get_pim_adapter),
    tms: TmsCapacityAdapter = Depends(get_tms_adapter),
    correlation_id: str = Depends(get_correlation_id),
) -> OrderDetail:
    status, result = OrderCompositionService(db, pim, tms).create(body, user, idempotency_key, correlation_id)
    response.status_code = status
    return OrderDetail(**result)


@router.get("", response_model=OrderListResponse)
def list_orders(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(require_roles("customer", "care", "crew", "admin")),
    db: Session = Depends(get_db),
    pim: PimAdapter = Depends(get_pim_adapter),
    tms: TmsCapacityAdapter = Depends(get_tms_adapter),
) -> OrderListResponse:
    return OrderCompositionService(db, pim, tms).list_orders(user, limit, offset)


@router.get("/{order_id}", response_model=OrderDetail)
def get_order(
    order_id: uuid.UUID,
    user: User = Depends(require_roles("customer", "care", "crew", "admin")),
    db: Session = Depends(get_db),
    pim: PimAdapter = Depends(get_pim_adapter),
    tms: TmsCapacityAdapter = Depends(get_tms_adapter),
) -> OrderDetail:
    return OrderCompositionService(db, pim, tms).get(order_id, user)


@router.post("/{order_id}/capacity-reservations", response_model=ReservationResponse, status_code=201)
def reserve_capacity(
    order_id: uuid.UUID,
    response: Response,
    idempotency_key: str = Header(default="", alias="Idempotency-Key"),
    user: User = Depends(require_roles("customer", "care", "admin")),
    db: Session = Depends(get_db),
    tms: TmsCapacityAdapter = Depends(get_tms_adapter),
    correlation_id: str = Depends(get_correlation_id),
) -> ReservationResponse:
    status, result = ReservationService(db, tms).reserve(order_id, user, idempotency_key, correlation_id)
    response.status_code = status
    return ReservationResponse(**result)
