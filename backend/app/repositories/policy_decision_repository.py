"""policy_decision persistence plus the case/order reads evaluation needs."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.commerce import Order, OrderLine
from app.models.fulfilment import PostPurchaseCase
from app.models.policy import PolicyDecision, PolicyRuleVersion


class PolicyDecisionRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def case(self, case_id: uuid.UUID) -> PostPurchaseCase | None:
        return self.db.get(PostPurchaseCase, case_id)

    def line_and_order(self, line_id: uuid.UUID) -> tuple[OrderLine, Order] | None:
        line = self.db.get(OrderLine, line_id)
        if line is None:
            return None
        order = self.db.get(Order, line.order_id)
        return (line, order) if order is not None else None

    def add(self, decision: PolicyDecision) -> PolicyDecision:
        self.db.add(decision)
        self.db.flush()
        return decision

    def for_case(self, case_id: uuid.UUID) -> list[PolicyDecision]:
        return list(self.db.scalars(
            select(PolicyDecision).where(PolicyDecision.case_id == case_id).order_by(PolicyDecision.decided_at)
        ))

    def rule(self, rule_version_id: uuid.UUID) -> PolicyRuleVersion | None:
        return self.db.get(PolicyRuleVersion, rule_version_id)
