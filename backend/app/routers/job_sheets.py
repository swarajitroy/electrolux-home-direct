from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.adapters.stubs.tms_job_stub import TmsJobStub
from app.adapters.tms_job import TmsJobAdapter
from app.core.deps import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.job_sheet import JobSheetResponse
from app.services.fulfilment_service import FulfilmentService

router = APIRouter(prefix="/orders", tags=["job-sheet"])

_tms_job = TmsJobStub()


def get_tms_job_adapter() -> TmsJobAdapter:
    return _tms_job


@router.get("/{order_id}/job-sheet", response_model=JobSheetResponse)
def get_job_sheet(
    order_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> JobSheetResponse:
    """Crew, care and admin see versions with payloads and history; the owning customer sees status only."""
    return FulfilmentService(db).read(order_id, user)
