from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class FitCheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sku: str = Field(min_length=1, max_length=64)
    order_line_id: uuid.UUID | None = None
    method: Literal["manual", "photo_assisted"] = "manual"
    cutout_width_mm: float = Field(gt=0, le=5000)
    cutout_height_mm: float = Field(gt=0, le=5000)
    cutout_depth_mm: float = Field(gt=0, le=5000)
    door_swing_clear: bool = True
    ventilation_gap_mm: float | None = Field(default=None, ge=0, le=1000)
    doorway_width_mm: float | None = Field(default=None, gt=0, le=5000)
    has_stairs: bool = False
    has_lift: bool = False


class FitCheckResponse(BaseModel):
    id: uuid.UUID
    sku: str
    order_line_id: uuid.UUID | None
    method: str
    result: Literal["fits", "fits_with_kit", "does_not_fit"]
    reasons: list[str]
    measurements: dict[str, object]
    created_at: datetime
