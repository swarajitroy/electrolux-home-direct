from __future__ import annotations

import uuid

from pydantic import BaseModel, Field


class DispatchRequest(BaseModel):
    serial_number: str = Field(min_length=1, max_length=64)
    order_line_id: uuid.UUID | None = None


class DispatchResponse(BaseModel):
    order_id: uuid.UUID
    order_reference: str
    order_status: str
    order_line_id: uuid.UUID
    serial_number: str
    asset_id: uuid.UUID
    asset_registration_status: str
    capture_requested: bool
    idempotent_replay: bool
