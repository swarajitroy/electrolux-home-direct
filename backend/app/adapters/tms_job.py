"""Transport-management job-sheet adapter contract (FR-008)."""
from __future__ import annotations

from typing import Any, Protocol


class JobSheetRejected(Exception):
    """The partner refused the job sheet version (duplicate or malformed). Retrying will not help."""


class TmsJobAdapter(Protocol):
    def send_job_sheet(self, order_reference: str, version: int, payload: dict[str, Any], correlation_id: str) -> str:
        """Send one minimum-data version. Returns the partner reference; raises JobSheetRejected."""
        ...
