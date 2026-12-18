from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DamageCaseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_line_id: uuid.UUID
    reason: str = Field(default="damaged", pattern="^damaged$")
    description: str | None = Field(default=None, max_length=1000)
    photo_references: list[str] = Field(default_factory=list, max_length=10)
    customer_id: int | None = None  # care only: file on the customer's behalf


class DamageCaseResponse(BaseModel):
    id: uuid.UUID
    reference: str
    order_line_id: uuid.UUID
    order_reference: str
    item_name: str
    case_type: str
    reason: str
    status: str
    channel: str
    photo_count: int
    created_at: datetime
