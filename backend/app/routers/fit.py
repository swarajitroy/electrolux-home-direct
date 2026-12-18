from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.adapters.pim import PimAdapter
from app.core.deps import get_correlation_id, require_roles
from app.database import get_db
from app.models.user import User
from app.routers.catalogue import get_pim_adapter
from app.schemas.fit import FitCheckRequest, FitCheckResponse
from app.services.fit_service import FitService

router = APIRouter(prefix="/fit-checks", tags=["fit"])


@router.post("", response_model=FitCheckResponse, status_code=201)
def create_fit_check(
    body: FitCheckRequest,
    user: User = Depends(require_roles("customer")),
    db: Session = Depends(get_db),
    pim: PimAdapter = Depends(get_pim_adapter),
    correlation_id: str = Depends(get_correlation_id),
) -> FitCheckResponse:
    result = FitService(db, pim).check(body, user, correlation_id)
    db.commit()
    return result
