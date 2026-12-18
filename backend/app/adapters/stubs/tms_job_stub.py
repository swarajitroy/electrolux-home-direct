from __future__ import annotations

from typing import Any, Literal

from app.adapters import PartnerTimeout
from app.adapters.tms_job import JobSheetRejected

Mode = Literal["ok", "timeout"]
REQUIRED_KEYS = ("order_reference", "job_type", "appliance", "window", "services", "access")


class TmsJobStub:
    """Accepts a well-formed version once; rejects a duplicate (order, version) or a malformed payload."""

    def __init__(self, mode: Mode = "ok") -> None:
        self.mode = mode
        self.received: dict[tuple[str, int], dict[str, Any]] = {}

    def send_job_sheet(self, order_reference: str, version: int, payload: dict[str, Any], correlation_id: str) -> str:
        if self.mode == "timeout":
            raise PartnerTimeout("tms_job")
        missing = [k for k in REQUIRED_KEYS if k not in payload]
        if missing:
            raise JobSheetRejected(f"malformed job sheet: missing {', '.join(missing)}")
        key = (order_reference, version)
        if key in self.received:
            raise JobSheetRejected("duplicate job sheet version")
        self.received[key] = payload
        return f"TMS-JOB-{order_reference}-v{version}"
