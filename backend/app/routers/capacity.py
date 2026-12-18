from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.adapters.stubs.tms_capacity_stub import TmsCapacityStub
from app.adapters.tms_capacity import TmsCapacityAdapter
from app.core.deps import get_correlation_id
from app.database import get_db
from app.schemas.capacity import CapacityQuery, CapacityWindowsResponse
from app.services.capacity_service import CapacityService

router = APIRouter(prefix="/capacity", tags=["capacity"])

_tms = TmsCapacityStub()


def get_tms_adapter() -> TmsCapacityAdapter:
    return _tms


def get_capacity_service(db: Session = Depends(get_db), tms: TmsCapacityAdapter = Depends(get_tms_adapter)) -> CapacityService:
    return CapacityService(db, tms)


@router.post("/windows/query", response_model=CapacityWindowsResponse)
def query_windows(
    body: CapacityQuery,
    service: CapacityService = Depends(get_capacity_service),
    correlation_id: str = Depends(get_correlation_id),
) -> CapacityWindowsResponse:
    return service.query_windows(body, correlation_id)
