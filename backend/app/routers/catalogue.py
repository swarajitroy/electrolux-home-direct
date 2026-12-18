from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.adapters.erp import ErpAvailabilityAdapter
from app.adapters.pim import PimAdapter
from app.adapters.stubs.erp_stub import ErpStub
from app.adapters.stubs.pim_stub import PimStub
from app.core.deps import get_correlation_id
from app.database import get_db
from app.routers.capacity import get_capacity_service
from app.schemas.catalogue import EligibilityRequest, EligibilityResponse
from app.services.capacity_service import CapacityService
from app.services.catalogue_service import CatalogueEligibilityService

router = APIRouter(prefix="/catalogue", tags=["catalogue"])

_pim = PimStub()
_erp = ErpStub()


def get_pim_adapter() -> PimAdapter:
    return _pim


def get_erp_adapter() -> ErpAvailabilityAdapter:
    return _erp


@router.post("/eligibility", response_model=EligibilityResponse)
def evaluate_eligibility(
    body: EligibilityRequest,
    db: Session = Depends(get_db),
    pim: PimAdapter = Depends(get_pim_adapter),
    erp: ErpAvailabilityAdapter = Depends(get_erp_adapter),
    capacity: CapacityService = Depends(get_capacity_service),
    correlation_id: str = Depends(get_correlation_id),
) -> EligibilityResponse:
    result = CatalogueEligibilityService(db, pim, erp, capacity).evaluate(body, correlation_id)
    db.commit()  # persists only the guardrail audit rows
    return result
