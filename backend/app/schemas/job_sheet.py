from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class JobSheetPayloadOut(BaseModel):
    """Shape of a job sheet payload; loose nested values because early versions carry nulls."""

    order_reference: str | None = None
    job_type: str | None = None
    appliance: dict[str, Any] | None = None
    order_line_ids: list[str] | None = None
    window: dict[str, Any] | None = None
    services: dict[str, Any] | None = None
    fit: dict[str, Any] | None = None
    access: dict[str, Any] | None = None


class JobSheetVersionOut(BaseModel):
    id: uuid.UUID
    version: int
    status: str
    created_at: datetime
    payload: JobSheetPayloadOut | None = None  # staff only; the owning customer sees status, never the payload


class JobSheetHistoryEntry(BaseModel):
    version: int
    status: str
    created_at: datetime
    changed_fields: list[str]


class JobSheetResponse(BaseModel):
    order_id: uuid.UUID
    order_reference: str
    order_line_ids: list[uuid.UUID]
    order_status: str
    current_version: int | None
    current_status: str | None
    versions: list[JobSheetVersionOut] = Field(default_factory=list)
    history: list[JobSheetHistoryEntry] = Field(default_factory=list)
