from __future__ import annotations

from typing import Literal

from app.adapters import PartnerMalformedResponse, PartnerTimeout
from app.adapters.pim import PimProduct

Mode = Literal["ok", "timeout", "malformed"]

# Sample catalogue; prices are sample configuration, not market data.
DEFAULT_PRODUCTS: list[PimProduct] = [
    PimProduct("FRIDGE-FF-600", "Frost-free fridge freezer", "EHD-FF600", "fridge_freezer", "large", 129900, "EUR",
               {"compact": False, "capacity_litres": 360}, {"width": 600, "height": 1850, "depth": 640}),
    PimProduct("WASH-8KG-A", "8 kg washing machine", "EHD-WM8", "washing_machine", "large", 74900, "EUR",
               {"compact": False, "load_kg": 8}, {"width": 600, "height": 850, "depth": 600}),
    PimProduct("DISH-BU-60", "Built-under dishwasher", "EHD-DW60", "dishwasher", "built_under", 59900, "EUR",
               {"compact": False, "place_settings": 13}, {"width": 600, "height": 820, "depth": 570}),
    PimProduct("FRIDGE-CMP-50", "Compact fridge", "EHD-CF50", "fridge", "compact", 32900, "EUR",
               {"compact": True, "capacity_litres": 120}, {"width": 500, "height": 850, "depth": 540}),
    PimProduct("DRY-HP-8", "Heat-pump tumble dryer", "EHD-TD8", "tumble_dryer", "large", 69900, "EUR",
               {"compact": False, "load_kg": 8}, {"width": 600, "height": 850, "depth": 640}),
]


class PimStub:
    def __init__(self, products: list[PimProduct] | None = None, mode: Mode = "ok") -> None:
        self.products = list(DEFAULT_PRODUCTS if products is None else products)
        self.mode = mode
        self.calls = 0

    def list_products(self, market: str, correlation_id: str) -> list[PimProduct]:
        self.calls += 1
        if self.mode == "timeout":
            raise PartnerTimeout("pim")
        if self.mode == "malformed":
            raise PartnerMalformedResponse("pim")
        return list(self.products)
