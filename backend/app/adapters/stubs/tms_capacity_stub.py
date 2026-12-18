from __future__ import annotations

from datetime import datetime
from typing import Literal

from app.adapters import PartnerMalformedResponse, PartnerTimeout

Mode = Literal["ok", "timeout", "malformed"]

# Outward code (first part of the postcode) -> delivery zone. Sample fixtures only.
DEFAULT_ZONES: dict[str, str] = {"HD1": "ZONE-HD1"}


class TmsCapacityStub:
    def __init__(self, zones: dict[str, str] | None = None, mode: Mode = "ok") -> None:
        self.zones = dict(DEFAULT_ZONES if zones is None else zones)
        self.mode = mode
        self.calls = 0
        self.refuse_holds = False
        self.refuse_commits = False
        self.commit_mode: Mode = "ok"
        self.commits: dict[str, str] = {}  # booking reference -> window_id
        self.holds: dict[str, str] = {}  # partner_reference -> window_id (active only)
        self.released: list[str] = []

    def _fail_if_needed(self, name: str) -> None:
        if self.mode == "timeout":
            raise PartnerTimeout(name)
        if self.mode == "malformed":
            raise PartnerMalformedResponse(name)

    def resolve_zone(self, postcode: str, correlation_id: str) -> str | None:
        self.calls += 1
        self._fail_if_needed("tms")
        parts = postcode.strip().upper().split()
        return self.zones.get(parts[0]) if parts else None

    def hold(self, window_id: str, quote_id: str, expires_at: datetime, correlation_id: str) -> str | None:
        self.calls += 1
        self._fail_if_needed("tms")
        if self.refuse_holds:
            return None
        reference = f"TMS-HOLD-{quote_id}"
        self.holds[reference] = window_id
        return reference

    def release(self, partner_reference: str, correlation_id: str) -> None:
        self.calls += 1
        self._fail_if_needed("tms")
        if self.holds.pop(partner_reference, None) is not None:
            self.released.append(partner_reference)

    def commit(self, window_id: str, order_reference: str, hold_reference: str | None, correlation_id: str) -> str | None:
        self.calls += 1
        if self.commit_mode == "timeout":
            raise PartnerTimeout("tms")
        if self.commit_mode == "malformed":
            raise PartnerMalformedResponse("tms")
        self._fail_if_needed("tms")
        if self.refuse_commits:
            return None
        reference = f"TMS-BKG-{order_reference}"
        self.commits[reference] = window_id
        if hold_reference:
            self.holds.pop(hold_reference, None)
        return reference
