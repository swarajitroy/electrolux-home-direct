from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.commerce import Order, OrderLine
from app.models.fulfilment import Asset


class AssetRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def order(self, order_id: uuid.UUID) -> Order | None:
        return self.db.get(Order, order_id)

    def lines(self, order_id: uuid.UUID) -> list[OrderLine]:
        return list(self.db.scalars(select(OrderLine).where(OrderLine.order_id == order_id).order_by(OrderLine.created_at)))

    def line_by_serial(self, serial: str) -> OrderLine | None:
        return self.db.scalars(select(OrderLine).where(OrderLine.serial_number == serial)).first()

    def asset_for_line(self, line_id: uuid.UUID) -> Asset | None:
        return self.db.scalars(select(Asset).where(Asset.order_line_id == line_id)).first()

    def asset_by_serial(self, serial: str) -> Asset | None:
        return self.db.scalars(select(Asset).where(Asset.serial_number == serial)).first()

    def asset(self, asset_id: uuid.UUID) -> Asset | None:
        return self.db.get(Asset, asset_id)
