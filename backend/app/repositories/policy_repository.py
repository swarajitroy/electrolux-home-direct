"""approved_policy_configuration and policy_rule_version reads."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.policy import ApprovedPolicyConfiguration, PolicyRuleVersion


class PolicyRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def active_configuration(self, market: str, config_key: str, now: datetime) -> ApprovedPolicyConfiguration | None:
        stmt = (
            select(ApprovedPolicyConfiguration)
            .where(
                ApprovedPolicyConfiguration.market == market,
                ApprovedPolicyConfiguration.config_key == config_key,
                ApprovedPolicyConfiguration.active.is_(True),
                ApprovedPolicyConfiguration.effective_from <= now,
            )
            .order_by(ApprovedPolicyConfiguration.effective_from.desc())
            .limit(1)
        )
        return self.db.scalars(stmt).first()

    def configuration_version(self, market: str, config_key: str, version: str) -> ApprovedPolicyConfiguration | None:
        return self.db.scalars(
            select(ApprovedPolicyConfiguration).where(
                ApprovedPolicyConfiguration.market == market,
                ApprovedPolicyConfiguration.config_key == config_key,
                ApprovedPolicyConfiguration.version == version,
            )
        ).first()

    def rule_version(self, rule_version_id: uuid.UUID) -> PolicyRuleVersion | None:
        return self.db.get(PolicyRuleVersion, rule_version_id)

    def rule_by_key(self, rule_id: str, version: str) -> PolicyRuleVersion | None:
        return self.db.scalars(
            select(PolicyRuleVersion).where(PolicyRuleVersion.rule_id == rule_id, PolicyRuleVersion.version == version)
        ).first()
