"""CapacityService: bookable windows by postcode zone, size class and services (FR-002). Read-only."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.adapters import call_with_retry
from app.adapters.tms_capacity import TmsCapacityAdapter
from app.core.timeutil import utcnow
from app.models.commerce import CapacityWindow
from app.repositories.capacity_repository import CapacityRepository
from app.schemas.capacity import CapacityQuery, CapacityWindowOut, CapacityWindowsResponse

NO_WINDOW_MESSAGE = "No delivery window is available"


class CapacityService:
    def __init__(self, db: Session, tms: TmsCapacityAdapter) -> None:
        self.repo = CapacityRepository(db)
        self.tms = tms

    def resolve_zone(self, postcode: str, correlation_id: str) -> str | None:
        return call_with_retry(lambda: self.tms.resolve_zone(postcode, correlation_id))

    def earliest_window(self, zone: str, size_class: str) -> CapacityWindow | None:
        found = self.repo.bookable_windows(zone, size_class, utcnow(), 1)
        return found[0] if found else None

    def query_windows(self, query: CapacityQuery, correlation_id: str) -> CapacityWindowsResponse:
        zone = self.resolve_zone(query.postcode, correlation_id)
        _ = query.services or ["delivery"]  # services are validated; every service shares the delivery window
        rows = self.repo.bookable_windows(zone, query.size_class, utcnow(), query.limit) if zone else []
        windows = [CapacityWindowOut(id=w.id, starts_at=w.starts_at, ends_at=w.ends_at) for w in rows]
        return CapacityWindowsResponse(windows=windows, message=None if windows else NO_WINDOW_MESSAGE)
