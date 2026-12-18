from __future__ import annotations

from typing import Literal

from app.adapters import PartnerMalformedResponse, PartnerTimeout

Mode = Literal["ok", "timeout", "malformed"]


class ErpStub:
    """Everything is in stock except SKUs listed in out_of_stock."""

    def __init__(self, out_of_stock: set[str] | None = None, mode: Mode = "ok") -> None:
        self.out_of_stock = out_of_stock or set()
        self.mode = mode
        self.calls = 0

    def available_skus(self, market: str, skus: list[str], correlation_id: str) -> set[str]:
        self.calls += 1
        if self.mode == "timeout":
            raise PartnerTimeout("erp")
        if self.mode == "malformed":
            raise PartnerMalformedResponse("erp")
        return {s for s in skus if s not in self.out_of_stock}
