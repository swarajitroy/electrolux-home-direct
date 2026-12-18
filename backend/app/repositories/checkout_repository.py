"""checkout_quote / capacity_hold persistence: queries only."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.commerce import CapacityHold, CapacityWindow, CheckoutQuote


class CheckoutRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def window(self, window_id: uuid.UUID) -> CapacityWindow | None:
        return self.db.get(CapacityWindow, window_id)

    def quote(self, quote_id: uuid.UUID) -> CheckoutQuote | None:
        return self.db.get(CheckoutQuote, quote_id)

    def hold_for_quote(self, quote_id: uuid.UUID) -> CapacityHold | None:
        return self.db.scalars(select(CapacityHold).where(CapacityHold.checkout_quote_id == quote_id)).first()

    def active_quotes(self, customer_id: int, sku: str) -> list[CheckoutQuote]:
        stmt = select(CheckoutQuote).where(
            CheckoutQuote.customer_id == customer_id, CheckoutQuote.sku == sku, CheckoutQuote.status == "quoted"
        )
        return list(self.db.scalars(stmt))

    def active_hold_count(self, window_id: uuid.UUID, now: datetime) -> int:
        stmt = select(func.count(CapacityHold.id)).where(
            CapacityHold.window_id == window_id, CapacityHold.status == "held", CapacityHold.expires_at > now
        )
        return int(self.db.scalar(stmt) or 0)

    def due_holds(self, now: datetime) -> list[CapacityHold]:
        stmt = select(CapacityHold).where(CapacityHold.status == "held", CapacityHold.expires_at <= now)
        return list(self.db.scalars(stmt))
