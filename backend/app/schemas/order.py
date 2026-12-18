"""Order and reservation schemas (FR-006, FR-007). Prices come from the stored quote, never the client."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class OrderCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    checkout_quote_id: uuid.UUID
    payment_id: uuid.UUID


class BookingOut(BaseModel):
    id: uuid.UUID
    status: str
    window_id: uuid.UUID
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    partner_reference: str | None = None
    installation_requested: bool
    haul_away_requested: bool


class OrderSummary(BaseModel):
    id: uuid.UUID
    reference: str
    status: str
    payment_status: str
    total_minor: int
    currency: str
    created_at: datetime


class OrderListResponse(BaseModel):
    items: list[OrderSummary]
    total: int


class OrderItem(BaseModel):
    order_line_id: uuid.UUID
    sku: str
    category: str
    price_minor: int
    serial_number: str | None = None


class FitResultOut(BaseModel):
    id: uuid.UUID
    result: str


class TimelineEvent(BaseModel):
    kind: str
    name: str
    occurred_at: datetime


class DamageCaseRef(BaseModel):
    id: uuid.UUID
    reference: str
    status: str


class OrderDetail(OrderSummary):
    booking: BookingOut | None = None
    services: dict[str, bool]
    item: OrderItem | None = None
    items: list[OrderItem]
    fit_result: FitResultOut | None = None
    timeline: list[TimelineEvent]
    damage_cases: list[DamageCaseRef]


class ReservationResponse(BaseModel):
    order_id: uuid.UUID
    order_status: str
    booking: BookingOut


def dump(model: BaseModel) -> dict[str, Any]:
    return model.model_dump(mode="json")
