from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.commerce import CapacityWindow, DeliveryBooking, FitCheck, Order, OrderLine
from app.models.fulfilment import JobSheetVersion


class JobSheetRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def order(self, order_id: uuid.UUID) -> Order | None:
        return self.db.get(Order, order_id)

    def order_by_reference(self, reference: str) -> Order | None:
        return self.db.scalars(select(Order).where(Order.reference == reference)).first()

    def lines(self, order_id: uuid.UUID) -> list[OrderLine]:
        return list(self.db.scalars(select(OrderLine).where(OrderLine.order_id == order_id).order_by(OrderLine.created_at)))

    def booking_window(self, order_id: uuid.UUID) -> tuple[DeliveryBooking, CapacityWindow] | None:
        stmt = (
            select(DeliveryBooking, CapacityWindow)
            .join(CapacityWindow, CapacityWindow.id == DeliveryBooking.window_id)
            .where(DeliveryBooking.order_id == order_id, DeliveryBooking.status.in_(("held", "committed")))
            .order_by(DeliveryBooking.updated_at.desc())
        )
        row = self.db.execute(stmt).first()
        return (row[0], row[1]) if row else None

    def fit_for_lines(self, line_ids: list[uuid.UUID]) -> FitCheck | None:
        if not line_ids:
            return None
        stmt = select(FitCheck).where(FitCheck.order_line_id.in_(line_ids)).order_by(FitCheck.created_at.desc())
        return self.db.scalars(stmt).first()

    def versions(self, order_id: uuid.UUID) -> list[JobSheetVersion]:
        stmt = select(JobSheetVersion).where(JobSheetVersion.order_id == order_id).order_by(JobSheetVersion.version)
        return list(self.db.scalars(stmt))

    def version(self, version_id: uuid.UUID) -> JobSheetVersion | None:
        return self.db.get(JobSheetVersion, version_id)

    def add(self, row: JobSheetVersion) -> JobSheetVersion:
        self.db.add(row)
        self.db.flush()
        return row

    @staticmethod
    def payload(row: JobSheetVersion) -> dict[str, Any]:
        return dict(row.payload_json)
