from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.commerce import CheckoutQuote, Order, PaymentAttempt


class PaymentRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, payment_id: uuid.UUID) -> PaymentAttempt | None:
        return self.db.get(PaymentAttempt, payment_id)

    def by_reference(self, reference: str) -> PaymentAttempt | None:
        return self.db.scalars(select(PaymentAttempt).where(PaymentAttempt.provider_reference == reference)).first()

    def for_order(self, order_id: uuid.UUID) -> list[PaymentAttempt]:
        stmt = select(PaymentAttempt).where(PaymentAttempt.order_id == order_id).order_by(PaymentAttempt.created_at)
        return list(self.db.scalars(stmt))

    def quote(self, quote_id: uuid.UUID) -> CheckoutQuote | None:
        return self.db.get(CheckoutQuote, quote_id)

    def order(self, order_id: uuid.UUID) -> Order | None:
        return self.db.get(Order, order_id)

    def add(self, attempt: PaymentAttempt) -> PaymentAttempt:
        self.db.add(attempt)
        self.db.flush()
        return attempt
