"""Payment request/response schemas. Token-only: there is deliberately no card-number, expiry or CVV field."""
from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PaymentAuthorizationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    checkout_quote_id: uuid.UUID
    payment_token: str = Field(min_length=1, max_length=128)
    amount_minor: int = Field(ge=1)
    currency: str = Field(min_length=3, max_length=8)


class PaymentCaptureRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event: Literal["dispatch", "delivery"] | None = None


class PaymentResponse(BaseModel):
    id: uuid.UUID
    status: Literal["authorized", "captured", "capture_pending", "capture_failed", "authorization_failed"]
    provider_reference: str
    amount_minor: int | None = None
    currency: str | None = None
    capture_event: str | None = None
