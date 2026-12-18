"""FR-014 order status read: delivered state, collection, asset, payment and messages."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel


class CollectionStatus(BaseModel):
    status: str
    label: str


class AssetSummary(BaseModel):
    asset_id: uuid.UUID
    serial_number: str
    registration_status: str


class MessageItem(BaseModel):
    kind: str
    channel: str
    status: str
    body: str
    sent_at: datetime | None


class OrderStatusResponse(BaseModel):
    order_id: uuid.UUID
    order_reference: str
    order_status: str
    delivered_at: datetime | None
    collection: CollectionStatus | None
    asset: AssetSummary | None
    payment_status: str
    payment_label: str
    messages: list[MessageItem]
    needs_attention: bool
