"""FR-016: deterministic policy evaluation. The locked statutory rule is evaluated first; the commercial rule only
when the statutory rule does not apply. Decisions are append-only; periods and fees come from approved configuration.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.errors import AppError, ConflictError, NotFoundError, PermissionDeniedError
from app.core.logging import get_logger
from app.core.timeutil import ensure_utc, utcnow
from app.models.fulfilment import PostPurchaseCase
from app.models.policy import PolicyDecision, PolicyRuleVersion
from app.models.user import User
from app.repositories.policy_decision_repository import PolicyDecisionRepository
from app.repositories.policy_repository import PolicyRepository
from app.schemas.policy import PolicyDecisionResponse
from app.services.audit_service import AuditService
from app.services.completion_service import delivered_at
from app.services.outbox_service import OutboxService
from app.services.policy_configuration_service import ApprovedConfigurationService, canonical_hash

CARE_ROLES = ("care", "admin")


class EvaluationFailure(Exception):
    """Internal failure: the case is marked evaluation_failed and no outcome is guessed."""


def canonical_inputs(state: str, reason: str, market: str, category: str, channel: str) -> dict[str, str]:
    return {
        "state": state.strip().lower(), "reason": reason.strip().lower(), "market": market.strip().upper(),
        "category": category.strip().lower(), "channel": channel.strip().lower(),
    }


def input_hash(inputs: dict[str, str]) -> str:
    return hashlib.sha256(json.dumps(inputs, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class PolicyEvaluationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = PolicyDecisionRepository(db)
        self.config = ApprovedConfigurationService(db)
        self.policy_repo = PolicyRepository(db)

    def evaluate(self, case_id: uuid.UUID, channel: str, user: User, correlation_id: str) -> PolicyDecisionResponse:
        case = self.repo.case(case_id)
        if case is None:
            raise NotFoundError("NOT_FOUND", "Case not found")
        found = self.repo.line_and_order(case.order_line_id)
        if found is None:
            raise NotFoundError("NOT_FOUND", "Order line not found")
        line, order = found
        if user.role not in CARE_ROLES and (user.role != "customer" or order.customer_id != user.id):
            raise PermissionDeniedError("FORBIDDEN", "Not allowed to evaluate this case")
        if order.status != "delivered" or case.reason != "damaged":
            raise ConflictError(
                "POLICY_PRECONDITION_FAILED", "Policy evaluation needs a delivered order and the reason 'damaged'"
            )
        inputs = canonical_inputs(order.status, case.reason, order.market, line.category, channel)
        try:
            outcome, fee, explanation, rule = self._decide(inputs, order)
        except EvaluationFailure as exc:
            self._fail(case, inputs, user, correlation_id, str(exc))
            raise AppError("INTERNAL_ERROR", "Policy evaluation failed; the case was not decided") from exc
        now = utcnow()
        decision = self.repo.add(PolicyDecision(
            case_id=case.id, rule_version_id=rule.id, input_hash=input_hash(inputs), outcome=outcome, fee_minor=fee,
            explanation=explanation, channel=channel, decided_at=now,
        ))
        case.status = "evaluated"
        case.updated_at = now
        AuditService(self.db).record(
            action="policy.decision_recorded", entity_type="policy_decision", entity_id=decision.id, outcome="success",
            correlation_id=correlation_id, actor=user,
            details={"rule_id": rule.rule_id, "rule_version": rule.version, "input_hash": decision.input_hash,
                     "channel": channel, "result": outcome, "case_id": str(case.id)},
        )
        OutboxService(self.db).publish(
            aggregate_type="post_purchase_case", aggregate_id=case.id, event_type="policy.decision_recorded",
            payload={"decision_id": str(decision.id), "case_id": str(case.id), "outcome": outcome,
                     "rule_id": rule.rule_id, "rule_version": rule.version, "input_hash": decision.input_hash},
            correlation_id=correlation_id,
        )
        self.db.commit()
        return self._response(case, decision, rule)

    # ----- rules -----------------------------------------------------------
    def _decide(self, inputs: dict[str, str], order: Any) -> tuple[str, int, str, PolicyRuleVersion]:
        settings = get_settings()
        market = inputs["market"]
        try:
            statutory_cfg = self.config.active(order.market, "statutory_rule") or self.config.active(market, "statutory_rule")
            if statutory_cfg is None or statutory_cfg.rule_version_id is None:
                raise EvaluationFailure("no active approved statutory rule")
            statutory = self.policy_repo.rule_version(statutory_cfg.rule_version_id)
            if statutory is None or not statutory.is_locked or statutory.legal_approved_at is None:
                raise EvaluationFailure("statutory rule is not locked with legal approval")
            if canonical_hash(statutory.definition_json) != statutory.rule_hash:
                raise EvaluationFailure("statutory rule hash mismatch")
            definition = statutory.definition_json
            period_days = int(definition.get("period_days", settings.STATUTORY_PERIOD_DAYS))
            elapsed = utcnow() - delivered_at(self.db, order)
            days = elapsed.total_seconds() / 86400
            applies = (
                definition.get("state", inputs["state"]) == inputs["state"]
                and definition.get("reason", inputs["reason"]) == inputs["reason"]
                and days <= period_days
            )
            if applies:
                return ("remedy_eligible", 0,
                        f"Statutory consumer rights apply: reported {days:.0f} days after delivery, "
                        f"within the {period_days}-day period ({statutory.rule_id} {statutory.version}).", statutory)
            commercial_cfg = self.config.active(order.market, "commercial_rule") or self.config.active(market, "commercial_rule")
            if commercial_cfg is None:
                raise EvaluationFailure("no active approved commercial rule")
            value = commercial_cfg.value_json
            commercial = self.policy_repo.rule_by_key(str(value.get("rule_id", "")), commercial_cfg.version) or statutory
            window = value.get("eligible_within_days")
            if value.get("outcome") != "ineligible" and window is not None and days <= int(window):
                fee = int(value.get("fee_minor", 0))
                return ("remedy_eligible", fee,
                        f"Commercial policy applies: within {int(window)} days of delivery "
                        f"({commercial.rule_id} {commercial.version}).",
                        commercial)
            return ("ineligible", 0,
                    f"Not eligible: reported {days:.0f} days after delivery, outside the {period_days}-day statutory period "
                    f"and no commercial rule applies ({commercial.rule_id} {commercial.version}).", commercial)
        except EvaluationFailure:
            raise
        except Exception as exc:  # never guess an outcome on an internal failure
            get_logger("policy").error("policy_evaluation_error", error=type(exc).__name__)
            raise EvaluationFailure(type(exc).__name__) from exc

    def _fail(self, case: PostPurchaseCase, inputs: dict[str, str], user: User, correlation_id: str, reason: str) -> None:
        case_id, actor_id, role = case.id, str(user.id), user.role
        self.db.rollback()
        fresh = self.repo.case(case_id)
        if fresh is not None:
            fresh.status = "evaluation_failed"
            fresh.updated_at = utcnow()
        AuditService(self.db).record(
            action="policy.evaluation_failed", entity_type="post_purchase_case", entity_id=case_id, outcome="failure",
            correlation_id=correlation_id, severity="critical", actor_id=actor_id, actor_role=role,
            details={"reason": reason, "input_hash": input_hash(inputs)},
        )
        self.db.commit()

    def _response(self, case: PostPurchaseCase, d: PolicyDecision, rule: PolicyRuleVersion) -> PolicyDecisionResponse:
        return PolicyDecisionResponse(
            decision_id=d.id, case_id=case.id, case_reference=case.reference, case_status=case.status,
            rule_id=rule.rule_id, rule_version=rule.version, rule_version_id=rule.id, input_hash=d.input_hash,
            outcome=d.outcome, fee_minor=d.fee_minor, currency=get_settings().CURRENCY,
            explanation=d.explanation, channel=d.channel, decided_at=ensure_utc(d.decided_at),
        )
