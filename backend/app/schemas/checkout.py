from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.catalogue import POSTCODE_PATTERN


class QuoteServices(BaseModel):
    model_config = ConfigDict(extra="forbid")

    installation: bool = False
    haul_away: bool = False


class CheckoutQuoteRequest(BaseModel):
    """Prices are never accepted from the client; the server derives every amount."""

    model_config = ConfigDict(extra="forbid")

    postcode: str = Field(min_length=3, max_length=12, pattern=POSTCODE_PATTERN)
    sku: str = Field(min_length=1, max_length=64)
    window_id: uuid.UUID
    services: QuoteServices = Field(default_factory=QuoteServices)
    fit_check_id: uuid.UUID | None = None


class FeeExplanation(BaseModel):
    rule_name: str
    version: str
    text: str


class QuoteAmounts(BaseModel):
    appliance_minor: int
    installation_minor: int
    haul_away_minor: int
    delivery_fee_minor: int
    total_minor: int
    currency: str


class CheckoutQuoteResponse(BaseModel):
    id: uuid.UUID
    sku: str
    window_id: uuid.UUID
    services: QuoteServices
    fit_check_id: uuid.UUID | None = None
    amounts: QuoteAmounts
    guardrail_version: str
    fee_explanation: FeeExplanation
    status: Literal["quoted", "consumed", "expired", "invalidated"]
    expires_at: datetime
    held_until: datetime
    superseded_quote_ids: list[uuid.UUID] = Field(default_factory=list)
