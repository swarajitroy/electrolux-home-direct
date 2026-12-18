"""Approved configuration lookup and the five-key market activation preflight (LLD 5.1)."""
from __future__ import annotations

import hashlib
import json
from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import ConflictError
from app.core.timeutil import utcnow
from app.models.policy import ApprovedPolicyConfiguration
from app.repositories.policy_repository import PolicyRepository

REQUIRED_KEYS = ("statutory_rule", "commercial_rule", "price_floor", "assortment", "capture_event")


def canonical_hash(value: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class ApprovedConfigurationService:
    def __init__(self, db: Session) -> None:
        self.repo = PolicyRepository(db)

    def active(self, market: str, config_key: str) -> ApprovedPolicyConfiguration | None:
        return self.repo.active_configuration(market, config_key, utcnow())

    def preflight_problems(self, market: str) -> list[str]:
        """Return every reason the market cannot be activated (empty list = ready)."""
        problems: list[str] = []
        configs: dict[str, ApprovedPolicyConfiguration] = {}
        for key in REQUIRED_KEYS:
            cfg = self.active(market, key)
            if cfg is None:
                problems.append(f"{key}: no active approved configuration")
                continue
            configs[key] = cfg
            if cfg.approval_status != "approved":
                problems.append(f"{key}: not approved")
            if canonical_hash(cfg.value_json) != cfg.value_hash:
                problems.append(f"{key}: value hash mismatch")
        statutory = configs.get("statutory_rule")
        if statutory is not None:
            rule = self.repo.rule_version(statutory.rule_version_id) if statutory.rule_version_id else None
            if rule is None:
                problems.append("statutory_rule: no referenced rule version")
            else:
                if not rule.is_locked or rule.legal_approved_at is None:
                    problems.append("statutory_rule: rule is not locked with legal approval")
                pinned = statutory.value_json.get("rule_hash")
                if canonical_hash(rule.definition_json) != rule.rule_hash or pinned != rule.rule_hash:
                    problems.append("statutory_rule: rule hash mismatch")
        capture = configs.get("capture_event")
        if capture is not None and capture.value_json.get("event") not in ("dispatch", "delivery"):
            problems.append("capture_event: must be dispatch or delivery")
        return problems

    def assert_activatable(self, market: str) -> None:
        problems = self.preflight_problems(market)
        if problems:
            raise ConflictError("CONFLICT", "Market activation rejected: " + "; ".join(problems))
