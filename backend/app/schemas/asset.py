from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel


class AssetOut(BaseModel):
    id: uuid.UUID
    serial_number: str
    product_sku: str
    registration_source: str
    registration_status: str
    customer_reference: str
    order_reference: str


class ServiceReference(BaseModel):
    status: Literal["found", "absent", "unavailable"]
    code: str


class AssetResponse(BaseModel):
    asset: AssetOut
    service_reference: ServiceReference
