"""job_sheet_version, fulfilment_evidence, asset, post_purchase_case, case_evidence."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.timeutil import UTCDateTime
from app.models.base import Base, JsonType, created_col, enum_check, updated_col, uuid_pk


class JobSheetVersion(Base):
    __tablename__ = "job_sheet_version"
    __table_args__ = (
        CheckConstraint("version > 0", name="version_positive"),
        enum_check("status", ("ready", "sent", "failed"), "status_enum"),
        UniqueConstraint("order_id", "version", name="uq_job_sheet_version_order_version"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = created_col()


class FulfilmentEvidence(Base):
    __tablename__ = "fulfilment_evidence"
    __table_args__ = (
        enum_check("collection_status", ("collected", "declined", "exceptioned", "not_requested"), "collection_enum"),
        Index("ix_fulfilment_evidence_order", "order_id", "occurred_at"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id"), nullable=False)
    photo_references_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    signature_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    collection_status: Mapped[str] = mapped_column(String(16), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


class Asset(Base):
    __tablename__ = "asset"
    __table_args__ = (
        CheckConstraint("registration_source = 'd2c'", name="source_d2c"),
        enum_check("registration_status", ("registration_pending", "registered", "registration_failed"), "status_enum"),
        Index("ix_asset_customer", "customer_id"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    order_line_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("order_line.id"), unique=True, nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("app_user.id"), nullable=False)
    serial_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    product_sku: Mapped[str] = mapped_column(String(64), nullable=False)
    registration_source: Mapped[str] = mapped_column(String(16), nullable=False)
    registration_status: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = created_col()
    updated_at: Mapped[datetime] = updated_col()


class PostPurchaseCase(Base):
    __tablename__ = "post_purchase_case"
    __table_args__ = (
        CheckConstraint("case_type = 'damage'", name="type_damage"),
        CheckConstraint("reason = 'damaged'", name="reason_damaged"),
        enum_check("status", ("submitted", "evaluated", "evaluation_failed"), "status_enum"),
        enum_check("channel", ("web", "care"), "channel_enum"),
        Index("ix_case_line_status", "order_line_id", "status"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    reference: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    order_line_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("order_line.id"), nullable=False)
    case_type: Mapped[str] = mapped_column(String(16), nullable=False)
    reason: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    channel: Mapped[str] = mapped_column(String(8), nullable=False)
    created_at: Mapped[datetime] = created_col()
    updated_at: Mapped[datetime] = updated_col()


class CaseEvidence(Base):
    __tablename__ = "case_evidence"
    __table_args__ = (Index("ix_case_evidence_case", "case_id"),)
    id: Mapped[uuid.UUID] = uuid_pk()
    case_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("post_purchase_case.id"), nullable=False)
    object_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    media_type: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = created_col()
