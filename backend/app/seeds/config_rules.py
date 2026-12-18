"""Approved configuration for the pilot market (ORDER 20). Sample values, never hard-coded market facts."""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.timeutil import utcnow
from app.models.policy import ApprovedPolicyConfiguration, PolicyRuleVersion
from app.services.policy_configuration_service import canonical_hash

ORDER = 20

VERSION = "v1"
APPROVER = "seed: sample governance approval"
PRICE_FLOORS_MINOR: dict[str, int] = {
    "FRIDGE-FF-600": 129900,
    "WASH-8KG-A": 74900,
    "DISH-BU-60": 59900,
    "FRIDGE-CMP-50": 32900,
    "DRY-HP-8": 69900,
}
SAMPLE_FEES_MINOR = {"delivery": 2900, "installation": 4900, "haul_away": 0}


def _rule(db: Session, rule_id: str, locked: bool, precedence: int, definition: dict[str, Any]) -> PolicyRuleVersion:
    existing = db.scalars(
        select(PolicyRuleVersion).where(PolicyRuleVersion.rule_id == rule_id, PolicyRuleVersion.version == VERSION)
    ).first()
    if existing:
        return existing
    now = utcnow()
    row = PolicyRuleVersion(
        rule_id=rule_id,
        version=VERSION,
        is_locked=locked,
        precedence=precedence,
        definition_json=definition,
        rule_hash=canonical_hash(definition),
        legal_approved_at=now - timedelta(days=30) if locked else None,
        effective_from=now - timedelta(days=30),
        created_at=now,
    )
    db.add(row)
    db.flush()
    return row


def _config(
    db: Session, market: str, key: str, value: dict[str, Any], rule: PolicyRuleVersion | None = None
) -> None:
    exists = db.scalars(
        select(ApprovedPolicyConfiguration).where(
            ApprovedPolicyConfiguration.market == market,
            ApprovedPolicyConfiguration.config_key == key,
            ApprovedPolicyConfiguration.version == VERSION,
        )
    ).first()
    if exists:
        return
    now = utcnow()
    db.add(
        ApprovedPolicyConfiguration(
            market=market,
            config_key=key,
            version=VERSION,
            approval_status="approved",
            approved_at=now - timedelta(days=7),
            approved_by=APPROVER,
            rule_version_id=rule.id if rule else None,
            value_hash=canonical_hash(value),
            value_json=value,
            effective_from=now - timedelta(days=7),
            active=True,
        )
    )


def seed(db: Session) -> None:
    s = get_settings()
    market = s.MARKET
    statutory = _rule(
        db,
        "damaged_on_delivery_statutory",
        True,
        1,
        {"state": "delivered", "reason": "damaged", "period_days": s.STATUTORY_PERIOD_DAYS, "remedy": "statutory"},
    )
    _rule(db, "damaged_on_delivery_commercial", False, 2, {"state": "delivered", "reason": "damaged", "goodwill": "sample"})
    _config(db, market, "statutory_rule", {"rule_id": statutory.rule_id, "rule_hash": statutory.rule_hash}, statutory)
    commercial = {"rule_id": "damaged_on_delivery_commercial", "fees_minor": SAMPLE_FEES_MINOR, "currency": s.CURRENCY}
    _config(db, market, "commercial_rule", commercial)
    _config(db, market, "price_floor", {"currency": s.CURRENCY, "floors": PRICE_FLOORS_MINOR})
    _config(db, market, "assortment", {"skus": sorted(PRICE_FLOORS_MINOR), "categories": [
        "fridge_freezer", "washing_machine", "dishwasher", "fridge", "tumble_dryer"]})
    _config(db, market, "capture_event", {"event": s.CAPTURE_EVENT})
    db.flush()
