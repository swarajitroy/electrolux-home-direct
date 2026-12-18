from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.commerce import Order, OrderLine
from app.models.fulfilment import Asset, FulfilmentEvidence


class FulfilmentEvidenceRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def order(self, order_id: uuid.UUID) -> Order | None:
        return self.db.get(Order, order_id)

    def latest(self, order_id: uuid.UUID) -> FulfilmentEvidence | None:
        return self.db.scalars(
            select(FulfilmentEvidence).where(FulfilmentEvidence.order_id == order_id)
            .order_by(FulfilmentEvidence.occurred_at.desc())
        ).first()

    def line(self, order_id: uuid.UUID) -> OrderLine | None:
        return self.db.scalars(select(OrderLine).where(OrderLine.order_id == order_id).order_by(OrderLine.created_at)).first()

    def asset_for_line(self, line_id: uuid.UUID) -> Asset | None:
        return self.db.scalars(select(Asset).where(Asset.order_line_id == line_id)).first()
