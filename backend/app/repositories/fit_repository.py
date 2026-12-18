from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.commerce import FitCheck, Order, OrderLine


class FitRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_owned_line(self, line_id: uuid.UUID) -> tuple[OrderLine, Order] | None:
        row = self.db.execute(
            select(OrderLine, Order).join(Order, Order.id == OrderLine.order_id).where(OrderLine.id == line_id)
        ).first()
        return (row[0], row[1]) if row else None

    def for_line(self, line_id: uuid.UUID) -> FitCheck | None:
        return self.db.scalars(select(FitCheck).where(FitCheck.order_line_id == line_id)).first()

    def add(self, row: FitCheck) -> FitCheck:
        self.db.add(row)
        self.db.flush()
        return row
