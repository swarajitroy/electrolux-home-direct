"""idempotency_record, outbox_event, work_item, audit_log, session, data_rights_request."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.timeutil import UTCDateTime
from app.models.base import Base, JsonType, created_col, enum_check, updated_col, uuid_pk

WORK_TYPES = (
    "outbox_dispatch", "job_sheet_delivery", "asset_registration", "payment_capture",
    "notification_delivery", "evidence_processing", "capacity_file_ingestion",
)
SEVERITIES = ("info", "warning", "security", "critical")


class IdempotencyRecord(Base):
    __tablename__ = "idempotency_record"
    __table_args__ = (
        UniqueConstraint("actor_id", "endpoint", "idempotency_key", name="uq_idempotency_record_actor_endpoint_key"),
        Index("ix_idempotency_record_expiry", "expires_at"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    endpoint: Mapped[str] = mapped_column(String(200), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    response_status: Mapped[int] = mapped_column(Integer, nullable=False)
    response_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    created_at: Mapped[datetime] = created_col()


class OutboxEvent(Base):
    __tablename__ = "outbox_event"
    __table_args__ = (
        enum_check("status", ("ready", "leased", "dispatched", "dead_letter"), "status_enum"),
        Index("ix_outbox_status_occurred", "status", "occurred_at"),
        Index("ix_outbox_aggregate", "aggregate_type", "aggregate_id"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    aggregate_type: Mapped[str] = mapped_column(String(64), nullable=False)
    aggregate_id: Mapped[str] = mapped_column(String(64), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    schema_version: Mapped[str] = mapped_column(String(16), nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    lease_expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


class WorkItem(Base):
    __tablename__ = "work_item"
    __table_args__ = (
        enum_check("work_type", WORK_TYPES, "type_enum"),
        enum_check("status", ("ready", "leased", "succeeded", "retryable_failure", "dead_letter"), "status_enum"),
        CheckConstraint("attempt_count >= 0", name="attempt_nonneg"),
        Index("ix_work_item_status_created", "status", "created_at"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    work_type: Mapped[str] = mapped_column(String(32), nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    lease_expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    created_at: Mapped[datetime] = created_col()
    updated_at: Mapped[datetime] = updated_col()


class AuditLog(Base):
    __tablename__ = "audit_log"
    __table_args__ = (
        enum_check("severity", SEVERITIES, "severity_enum"),
        Index("ix_audit_entity_occurred", "entity_type", "entity_id", "occurred_at"),
        Index("ix_audit_actor", "actor_id"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    actor_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    actor_role: Mapped[str | None] = mapped_column(String(16), nullable=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


class Session(Base):
    __tablename__ = "session"
    __table_args__ = (Index("ix_session_user_expiry", "user_id", "expires_at"),)
    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id"), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    issued_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    last_activity_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class DataRightsRequest(Base):
    __tablename__ = "data_rights_request"
    __table_args__ = (
        enum_check("request_type", ("access", "correction", "export", "deletion"), "type_enum"),
        enum_check("status", ("submitted", "in_progress", "completed", "rejected"), "status_enum"),
        Index("ix_data_rights_due", "status", "due_at"),
        Index("ix_data_rights_customer", "customer_id"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    customer_id: Mapped[int] = mapped_column(ForeignKey("app_user.id"), nullable=False)
    request_type: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    due_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    created_at: Mapped[datetime] = created_col()
    updated_at: Mapped[datetime] = updated_col()
