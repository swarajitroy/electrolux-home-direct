from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel


class NotificationRead(BaseModel):
    id: uuid.UUID
    order_id: uuid.UUID
    kind: str
    channel: str
    status: str
    body: str | None
    created_at: datetime
