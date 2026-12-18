from __future__ import annotations

from pydantic import BaseModel


class SupportConfig(BaseModel):
    hours: str
    phone: str
    email: str
    channels: list[str]


class CaptureEventConfig(BaseModel):
    event: str
    wording: str


class PublicConfig(BaseModel):
    market: str
    currency: str
    locale: str
    statutory_period_days: int
    support: SupportConfig
    capture_event: CaptureEventConfig
