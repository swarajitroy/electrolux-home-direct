from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.catalogue import POSTCODE_PATTERN


class CapacityQuery(BaseModel):
    postcode: str = Field(min_length=3, max_length=12, pattern=POSTCODE_PATTERN)
    size_class: str = Field(min_length=1, max_length=32)
    services: list[Literal["delivery", "installation", "haul_away"]] = Field(default_factory=list)
    limit: int = Field(default=10, ge=1, le=50)


class CapacityWindowOut(BaseModel):
    id: uuid.UUID
    starts_at: datetime
    ends_at: datetime


class CapacityWindowsResponse(BaseModel):
    windows: list[CapacityWindowOut]
    message: str | None = None
