from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.adapters.erp import ErpAvailabilityAdapter
from app.adapters.pim import PimAdapter
from app.adapters.tms_capacity import TmsCapacityAdapter
from app.core.deps import get_correlation_id, require_roles
from app.database import get_db
from app.models.user import User
from app.routers.capacity import get_tms_adapter
from app.routers.catalogue import get_erp_adapter, get_pim_adapter
from app.schemas.checkout import CheckoutQuoteRequest, CheckoutQuoteResponse
from app.services.checkout_service import CheckoutCompositionService

router = APIRouter(prefix="/checkout", tags=["checkout"])


@router.post("/quotes", response_model=CheckoutQuoteResponse, status_code=201)
def create_quote(
    body: CheckoutQuoteRequest,
    user: User = Depends(require_roles("customer")),
    db: Session = Depends(get_db),
    pim: PimAdapter = Depends(get_pim_adapter),
    erp: ErpAvailabilityAdapter = Depends(get_erp_adapter),
    tms: TmsCapacityAdapter = Depends(get_tms_adapter),
    correlation_id: str = Depends(get_correlation_id),
) -> CheckoutQuoteResponse:
    return CheckoutCompositionService(db, pim, erp, tms).create_quote(body, user, correlation_id)
