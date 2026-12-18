# ruff: noqa: E501
from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError, ConflictError
from app.core.timeutil import utcnow
from app.models.fulfilment import PostPurchaseCase
from app.models.platform import AuditLog, OutboxEvent
from app.models.policy import ApprovedPolicyConfiguration, PolicyDecision, PolicyRuleVersion
from app.models.user import User
from app.services.policy_configuration_service import canonical_hash
from app.services.policy_evaluation_service import PolicyEvaluationService, canonical_inputs, input_hash
from tests.factories import make_case, make_order, make_order_line


def _user(db: Session, email: str) -> User:
    return db.scalars(select(User).where(User.email == email)).one()


def _case(db: Session, order_ref: str, **kw: object) -> PostPurchaseCase:
    from app.models.commerce import Order, OrderLine

    order = db.scalars(select(Order).where(Order.reference == order_ref)).one()
    line = db.scalars(select(OrderLine).where(OrderLine.order_id == order.id)).first()
    assert line is not None
    return make_case(db, line, **kw)


def test_eligible_within_statutory_period(seeded: Session) -> None:
    case = _case(seeded, "HD-SAMPLE-0002")
    care = _user(seeded, "sara.care@homedirect.test")
    out = PolicyEvaluationService(seeded).evaluate(case.id, "care", care, "c1")
    assert out.outcome == "remedy_eligible" and out.fee_minor == 0 and out.rule_id == "damaged_on_delivery_statutory"
    assert out.execution_available is False
    seeded.refresh(case)
    assert case.status == "evaluated"
    assert seeded.scalars(select(AuditLog).where(AuditLog.action == "policy.decision_recorded")).one().details_json["input_hash"] == out.input_hash
    assert seeded.scalars(select(OutboxEvent).where(OutboxEvent.event_type == "policy.decision_recorded")).one()


def test_ineligible_after_period(seeded: Session) -> None:
    case = _case(seeded, "HD-SAMPLE-0003")
    out = PolicyEvaluationService(seeded).evaluate(case.id, "care", _user(seeded, "sara.care@homedirect.test"), "c2")
    assert out.outcome == "ineligible" and out.fee_minor == 0


def test_precondition_failure_for_non_delivered_line(seeded: Session) -> None:
    case = _case(seeded, "HD-SAMPLE-0004")
    with pytest.raises(ConflictError) as e:
        PolicyEvaluationService(seeded).evaluate(case.id, "web", _user(seeded, "daniel@homedirect.test"), "c3")
    assert e.value.code == "POLICY_PRECONDITION_FAILED"
    assert seeded.scalars(select(PolicyDecision)).all() == []


def test_same_inputs_web_and_care_same_outcome(seeded: Session) -> None:
    care = _user(seeded, "sara.care@homedirect.test")
    a = PolicyEvaluationService(seeded).evaluate(_case(seeded, "HD-SAMPLE-0002").id, "web", care, "c4")
    b = PolicyEvaluationService(seeded).evaluate(_case(seeded, "HD-SAMPLE-0002").id, "care", care, "c5")
    assert (a.outcome, a.fee_minor, a.rule_version_id) == (b.outcome, b.fee_minor, b.rule_version_id)


def test_canonicalisation_and_hash() -> None:
    a = canonical_inputs(" Delivered", "DAMAGED", "sample", "Washing_Machine ", "web")
    assert a == canonical_inputs("delivered", "damaged", "SAMPLE", "washing_machine", "web")
    assert input_hash(a) == input_hash(dict(reversed(list(a.items()))))
    assert input_hash(a) != input_hash({**a, "channel": "care"})


def _add_commercial(db: Session, definition_extra: dict[str, object], version: str) -> None:
    now = utcnow()
    rule = PolicyRuleVersion(
        rule_id="damaged_on_delivery_commercial", version=version, is_locked=False, precedence=2,
        definition_json={"x": version}, rule_hash=canonical_hash({"x": version}), effective_from=now, created_at=now,
    )
    db.add(rule)
    db.flush()
    for cfg in db.scalars(select(ApprovedPolicyConfiguration).where(ApprovedPolicyConfiguration.config_key == "commercial_rule")):
        cfg.active = False
    value = {"rule_id": "damaged_on_delivery_commercial", **definition_extra}
    db.add(ApprovedPolicyConfiguration(
        market="SAMPLE", config_key="commercial_rule", version=version, approval_status="approved", approved_at=now,
        approved_by="test", value_hash=canonical_hash(value), value_json=value, effective_from=now - timedelta(seconds=1), active=True,
    ))
    db.flush()


def test_statutory_locked_rule_beats_contradictory_commercial_rule(seeded: Session) -> None:
    _add_commercial(seeded, {"outcome": "ineligible"}, "v-contra")
    out = PolicyEvaluationService(seeded).evaluate(_case(seeded, "HD-SAMPLE-0002").id, "care", _user(seeded, "sara.care@homedirect.test"), "c6")
    assert out.outcome == "remedy_eligible" and out.rule_id == "damaged_on_delivery_statutory"


def test_commercial_applies_only_when_statutory_does_not(seeded: Session) -> None:
    _add_commercial(seeded, {"eligible_within_days": 120, "fee_minor": 1500}, "v-goodwill")
    out = PolicyEvaluationService(seeded).evaluate(_case(seeded, "HD-SAMPLE-0003").id, "care", _user(seeded, "sara.care@homedirect.test"), "c7")
    assert out.outcome == "remedy_eligible" and out.fee_minor == 1500 and out.rule_id == "damaged_on_delivery_commercial"


def test_prior_decisions_immutable_after_new_rule_version(seeded: Session) -> None:
    care = _user(seeded, "sara.care@homedirect.test")
    svc = PolicyEvaluationService(seeded)
    case = _case(seeded, "HD-SAMPLE-0003")
    first = svc.evaluate(case.id, "care", care, "c8")
    _add_commercial(seeded, {"eligible_within_days": 120, "fee_minor": 0}, "v-new")
    second = svc.evaluate(case.id, "care", care, "c9")
    assert first.outcome == "ineligible" and second.outcome == "remedy_eligible"
    old = seeded.get(PolicyDecision, first.decision_id)
    assert old is not None and old.outcome == "ineligible" and old.rule_version_id == first.rule_version_id
    assert len(seeded.scalars(select(PolicyDecision).where(PolicyDecision.case_id == case.id)).all()) == 2


def test_internal_failure_marks_case_and_never_guesses(seeded: Session) -> None:
    for cfg in seeded.scalars(select(ApprovedPolicyConfiguration).where(ApprovedPolicyConfiguration.config_key == "statutory_rule")):
        cfg.active = False
    case = _case(seeded, "HD-SAMPLE-0002")
    seeded.commit()
    with pytest.raises(AppError) as e:
        PolicyEvaluationService(seeded).evaluate(case.id, "care", _user(seeded, "sara.care@homedirect.test"), "c10")
    assert e.value.code == "INTERNAL_ERROR"
    seeded.refresh(case)
    assert case.status == "evaluation_failed"
    assert seeded.scalars(select(PolicyDecision)).all() == []


def test_unknown_case_and_other_customer(seeded: Session) -> None:
    from app.core.errors import NotFoundError, PermissionDeniedError

    svc = PolicyEvaluationService(seeded)
    with pytest.raises(NotFoundError):
        svc.evaluate(uuid.uuid4(), "web", _user(seeded, "daniel@homedirect.test"), "c")
    order = make_order(seeded, status="delivered")
    case = make_case(seeded, make_order_line(seeded, order))
    with pytest.raises(PermissionDeniedError):
        svc.evaluate(case.id, "web", _user(seeded, "daniel@homedirect.test"), "c")
