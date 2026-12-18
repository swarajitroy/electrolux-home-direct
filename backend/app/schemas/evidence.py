from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class EvidenceUploadResponse(BaseModel):
    reference: str
    media_type: str
    size_bytes: int
    sha256: str


class EvidenceUrlResponse(BaseModel):
    reference: str
    url: str
    expires_at: datetime
