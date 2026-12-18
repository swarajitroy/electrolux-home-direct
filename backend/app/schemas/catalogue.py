from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

POSTCODE_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9 \-]{1,10}[A-Za-z0-9]$"


class EligibilityRequest(BaseModel):
    postcode: str = Field(min_length=3, max_length=12, pattern=POSTCODE_PATTERN)
    market: str = Field(min_length=1, max_length=32)
    dimensions: dict[str, float] | None = None  # cut-out width/height/depth in mm
    filter: Literal["all", "fits_space", "compact"] = "all"


class EarliestWindowOut(BaseModel):
    id: uuid.UUID
    starts_at: datetime
    ends_at: datetime


class OfferOut(BaseModel):
    sku: str
    name: str
    model_reference: str
    category: str
    size_class: str
    attributes: dict[str, Any]
    price_minor: int = Field(ge=0)
    currency: str
    fits_space: bool
    earliest_window: EarliestWindowOut | None


class FilterCounts(BaseModel):
    all: int
    fits_space: int
    compact: int


class EligibilityResponse(BaseModel):
    offers: list[OfferOut]
    guardrail_version: str
    filter_counts: FilterCounts
    hidden_count: int
