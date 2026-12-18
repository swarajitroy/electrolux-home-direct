from __future__ import annotations

from app.adapters import PartnerTimeout
from app.adapters.service_management import (
    ServiceManagementProtocolError,
    ServiceManagementRejected,
    ServiceManagementUnavailable,
)

FOUND_REFERENCES = {"HD-SAMPLE-0002"}
MARKERS = {
    "-SMTIMEOUT": "timeout",
    "-SMDOWN": "unavailable",
    "-SMREJECT": "rejected",
    "-SMPROTO": "protocol_error",
    "-SMFOUND": "found",
}


class ServiceManagementStub:
    """Fixture-keyed by order reference marker; `mode` forces one outcome for every call (tests)."""

    def __init__(self, mode: str | None = None) -> None:
        self.mode = mode
        self.calls = 0

    def _mode_for(self, order_reference: str) -> str:
        if self.mode:
            return self.mode
        for marker, mode in MARKERS.items():
            if marker in order_reference:
                return mode
        return "found" if order_reference in FOUND_REFERENCES else "absent"

    def lookup(self, order_reference: str, correlation_id: str) -> bool:
        self.calls += 1
        mode = self._mode_for(order_reference)
        if mode == "timeout":
            raise PartnerTimeout("service_management")
        if mode == "unavailable":
            raise ServiceManagementUnavailable("down")
        if mode == "rejected":
            raise ServiceManagementRejected("refused")
        if mode == "protocol_error":
            raise ServiceManagementProtocolError("bad payload")
        return mode == "found"
