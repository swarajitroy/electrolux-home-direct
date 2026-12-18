from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

CollectionStatus = Literal["collected", "declined", "exceptioned", "not_requested"]


class DeliveryEvidenceRequest(BaseModel):
    photo_references: list[str] = Field(default_factory=list, max_length=20)
    signature_reference: str | None = Field(default=None, max_length=255)
    haul_away_status: CollectionStatus | None = None
    haul_away_reason: str | None = Field(default=None, max_length=500)


class DeliveryEvidenceResponse(BaseModel):
    order_id: uuid.UUID
    order_reference: str
    order_status: str
    evidence_id: uuid.UUID
    photo_count: int
    signature_captured: bool
    haul_away_status: str
    capture_requested: bool
    delivery_exception: bool
    idempotent_replay: bool


class EvidenceReadResponse(BaseModel):
    order_id: uuid.UUID
    order_reference: str
    order_status: str
    dispatch_serial_status: str
    serial_number: str | None
    photo_count: int
    signature_captured: bool
    haul_away_status: str | None
    evidence_complete: bool
    occurred_at: datetime | None
