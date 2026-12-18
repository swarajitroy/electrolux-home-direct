"""orders / order_line persistence and the reads behind GET /orders."""
from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.commerce import FitCheck, Order, OrderLine, PaymentAttempt
from app.models.fulfilment import PostPurchaseCase
from app.models.platform import AuditLog, OutboxEvent


class OrderRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, order_id: uuid.UUID) -> Order | None:
        return self.db.get(Order, order_id)

    def lines(self, order_id: uuid.UUID) -> list[OrderLine]:
        return list(self.db.scalars(select(OrderLine).where(OrderLine.order_id == order_id).order_by(OrderLine.created_at)))

    def payment(self, payment_id: uuid.UUID) -> PaymentAttempt | None:
        return self.db.get(PaymentAttempt, payment_id)

    def fit(self, fit_id: uuid.UUID) -> FitCheck | None:
        return self.db.get(FitCheck, fit_id)

    def fit_for_lines(self, line_ids: list[uuid.UUID]) -> FitCheck | None:
        if not line_ids:
            return None
        return self.db.scalars(select(FitCheck).where(FitCheck.order_line_id.in_(line_ids))).first()

    def list_page(self, customer_id: int | None, limit: int, offset: int) -> tuple[list[Order], int]:
        stmt = select(Order)
        count = select(func.count(Order.id))
        if customer_id is not None:
            stmt = stmt.where(Order.customer_id == customer_id)
            count = count.where(Order.customer_id == customer_id)
        rows = list(self.db.scalars(stmt.order_by(Order.created_at.desc(), Order.reference).limit(limit).offset(offset)))
        return rows, int(self.db.scalar(count) or 0)

    def damage_cases(self, line_ids: list[uuid.UUID]) -> list[PostPurchaseCase]:
        if not line_ids:
            return []
        stmt = select(PostPurchaseCase).where(PostPurchaseCase.order_line_id.in_(line_ids)).order_by(PostPurchaseCase.created_at)
        return list(self.db.scalars(stmt))

    def audit_rows(self, order: Order, payment_ids: list[uuid.UUID]) -> list[AuditLog]:
        ids = [str(order.id), *[str(p) for p in payment_ids]]
        stmt = select(AuditLog).where(AuditLog.entity_id.in_(ids)).order_by(AuditLog.occurred_at)
        return list(self.db.scalars(stmt))

    def outbox_rows(self, order_id: uuid.UUID) -> list[OutboxEvent]:
        stmt = select(OutboxEvent).where(OutboxEvent.aggregate_id == str(order_id)).order_by(OutboxEvent.occurred_at)
        return list(self.db.scalars(stmt))

    def payments_for(self, order_id: uuid.UUID) -> list[PaymentAttempt]:
        return list(self.db.scalars(select(PaymentAttempt).where(PaymentAttempt.order_id == order_id)))
