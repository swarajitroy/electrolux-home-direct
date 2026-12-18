"""PIM adapter contract: product data per market."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class PimProduct:
    sku: str
    name: str
    model_reference: str
    category: str
    size_class: str
    price_minor: int
    currency: str
    attributes: dict[str, Any] = field(default_factory=dict)
    cutout_mm: dict[str, float] = field(default_factory=dict)  # width/height/depth the product needs


class PimAdapter(Protocol):
    def list_products(self, market: str, correlation_id: str) -> list[PimProduct]: ...
