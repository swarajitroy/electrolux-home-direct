from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.commerce import Order, OrderLine
from app.models.fulfilment import CaseEvidence, PostPurchaseCase


class CaseRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def line_with_order(self, line_id: uuid.UUID) -> tuple[OrderLine, Order] | None:
        row = self.db.execute(
            select(OrderLine, Order).join(Order, Order.id == OrderLine.order_id).where(OrderLine.id == line_id)
        ).first()
        return (row[0], row[1]) if row else None

    def get(self, case_id: uuid.UUID) -> PostPurchaseCase | None:
        return self.db.get(PostPurchaseCase, case_id)

    def count(self) -> int:
        return int(self.db.scalar(select(func.count()).select_from(PostPurchaseCase)) or 0)

    def evidence(self, case_id: uuid.UUID) -> list[CaseEvidence]:
        return list(self.db.scalars(select(CaseEvidence).where(CaseEvidence.case_id == case_id)))

    def evidence_by_reference(self, reference: str) -> list[CaseEvidence]:
        return list(self.db.scalars(select(CaseEvidence).where(CaseEvidence.object_reference == reference)))

    def add(self, case: PostPurchaseCase, evidence: list[CaseEvidence]) -> None:
        self.db.add(case)
        self.db.flush()
        for ev in evidence:
            ev.case_id = case.id
            self.db.add(ev)
        self.db.flush()
