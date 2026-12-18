"""policy_rule_version, approved_policy_configuration, policy_decision."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.timeutil import UTCDateTime
from app.models.base import Base, JsonType, created_col, enum_check, updated_col, uuid_pk


class PolicyRuleVersion(Base):
    __tablename__ = "policy_rule_version"
    __table_args__ = (
        UniqueConstraint("rule_id", "version", name="uq_policy_rule_version_rule_version"),
        CheckConstraint("NOT is_locked OR legal_approved_at IS NOT NULL", name="locked_needs_approval"),
        Index("ix_policy_rule_effective", "effective_from", "precedence"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    is_locked: Mapped[bool] = mapped_column(Boolean, nullable=False)
    precedence: Mapped[int] = mapped_column(Integer, nullable=False)
    definition_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    rule_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    legal_approved_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    effective_from: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    created_at: Mapped[datetime] = created_col()


class ApprovedPolicyConfiguration(Base):
    __tablename__ = "approved_policy_configuration"
    __table_args__ = (
        enum_check(
            "config_key",
            ("statutory_rule", "commercial_rule", "price_floor", "assortment", "capture_event"),
            "key_enum",
        ),
        CheckConstraint("approval_status = 'approved'", name="status_approved"),
        UniqueConstraint("market", "config_key", "version", name="uq_approved_policy_configuration_key_version"),
        Index("ix_approved_policy_configuration_activation", "market", "config_key", "active", "effective_from"),
        Index("ix_approved_policy_configuration_rule", "rule_version_id"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    market: Mapped[str] = mapped_column(String(32), nullable=False)
    config_key: Mapped[str] = mapped_column(String(32), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    approval_status: Mapped[str] = mapped_column(String(16), nullable=False)
    approved_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    approved_by: Mapped[str] = mapped_column(String(200), nullable=False)
    rule_version_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("policy_rule_version.id"), nullable=True)
    value_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    value_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    effective_from: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = created_col()
    updated_at: Mapped[datetime] = updated_col()


class PolicyDecision(Base):
    __tablename__ = "policy_decision"
    __table_args__ = (
        enum_check("outcome", ("remedy_eligible", "ineligible"), "outcome_enum"),
        enum_check("channel", ("web", "care"), "channel_enum"),
        CheckConstraint("fee_minor >= 0", name="fee_nonneg"),
        Index("ix_policy_decision_case", "case_id", "decided_at"),
        Index("ix_policy_decision_rule", "rule_version_id"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    case_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("post_purchase_case.id"), nullable=False)
    rule_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("policy_rule_version.id"), nullable=False)
    input_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    outcome: Mapped[str] = mapped_column(String(24), nullable=False)
    fee_minor: Mapped[int] = mapped_column(Integer, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    channel: Mapped[str] = mapped_column(String(8), nullable=False)
    decided_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
