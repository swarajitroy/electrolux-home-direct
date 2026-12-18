"""Transport-management capacity adapter contract: postcode -> delivery zone, and slot holds."""
from __future__ import annotations

from datetime import datetime
from typing import Protocol


class TmsCapacityAdapter(Protocol):
    def resolve_zone(self, postcode: str, correlation_id: str) -> str | None:
        """Return the delivery zone serving the postcode, or None when it is not serviceable."""
        ...

    def hold(self, window_id: str, quote_id: str, expires_at: datetime, correlation_id: str) -> str | None:
        """Place a time-boxed hold on a window. Returns the partner reference, or None when refused."""
        ...

    def release(self, partner_reference: str, correlation_id: str) -> None:
        """Release a previously placed hold. Releasing an unknown or released hold is a no-op."""
        ...

    def commit(self, window_id: str, order_reference: str, hold_reference: str | None, correlation_id: str) -> str | None:
        """Turn a hold (or a direct request) into a booking. Returns the partner booking reference, or None when refused."""
        ...
