"""ERP availability adapter contract."""
from __future__ import annotations

from typing import Protocol


class ErpAvailabilityAdapter(Protocol):
    def available_skus(self, market: str, skus: list[str], correlation_id: str) -> set[str]:
        """Return the subset of skus that are in stock for the market."""
        ...
