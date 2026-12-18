"""orders, order_line, fit_check, capacity, quote, hold, booking, partner events, payment, notification."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.timeutil import UTCDateTime
from app.models.base import Base, JsonType, created_col, enum_check, updated_col, uuid_pk

ORDER_STATUSES = (
    "draft", "authorized", "created", "capacity_reserved", "job_sheet_issued",
    "dispatched", "delivered", "delivery_exception",
)


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        enum_check("status", ORDER_STATUSES, "status_enum"),
        CheckConstraint("total_minor >= 0", name="total_nonneg"),
        Index("ix_orders_customer_status", "customer_id", "status"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    reference: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("app_user.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    market: Mapped[str] = mapped_column(String(32), nullable=False)
    total_minor: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    payment_status: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = created_col()
    updated_at: Mapped[datetime] = updated_col()


class OrderLine(Base):
    __tablename__ = "order_line"
    __table_args__ = (
        CheckConstraint("price_minor >= 0", name="price_nonneg"),
        Index("ix_order_line_order", "order_id"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id"), nullable=False)
    sku: Mapped[str] = mapped_column(String(64), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    price_minor: Mapped[int] = mapped_column(Integer, nullable=False)
    serial_number: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    created_at: Mapped[datetime] = created_col()
    updated_at: Mapped[datetime] = updated_col()


class FitCheck(Base):
    __tablename__ = "fit_check"
    __table_args__ = (
        enum_check("method", ("manual", "photo_assisted"), "method_enum"),
        enum_check("result", ("fits", "fits_with_kit", "does_not_fit"), "result_enum"),
        Index("ix_fit_check_customer", "customer_id"),
        Index("ix_fit_check_sku", "sku"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    order_line_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("order_line.id"), unique=True, nullable=True)
    sku: Mapped[str] = mapped_column(String(64), nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("app_user.id"), nullable=False)
    method: Mapped[str] = mapped_column(String(32), nullable=False)
    measurements_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    result: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = created_col()


class CapacityWindow(Base):
    __tablename__ = "capacity_window"
    __table_args__ = (
        CheckConstraint("remaining_capacity >= 0", name="remaining_nonneg"),
        Index("ix_capacity_window_lookup", "postcode_zone", "size_class", "starts_at", "remaining_capacity"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    postcode_zone: Mapped[str] = mapped_column(String(32), nullable=False)
    size_class: Mapped[str] = mapped_column(String(32), nullable=False)
    starts_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    ends_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    remaining_capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = created_col()
    updated_at: Mapped[datetime] = updated_col()


class CheckoutQuote(Base):
    __tablename__ = "checkout_quote"
    __table_args__ = (
        enum_check("status", ("quoted", "consumed", "expired", "invalidated"), "status_enum"),
        CheckConstraint("subtotal_minor >= 0", name="subtotal_nonneg"),
        CheckConstraint("total_minor >= 0", name="total_nonneg"),
        CheckConstraint("price_floor_minor >= 0", name="floor_nonneg"),
        Index("ix_checkout_quote_customer_expiry", "customer_id", "status", "expires_at"),
        Index("ix_checkout_quote_window", "window_id", "status"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    customer_id: Mapped[int] = mapped_column(ForeignKey("app_user.id"), nullable=False)
    market: Mapped[str] = mapped_column(String(32), nullable=False)
    sku: Mapped[str] = mapped_column(String(64), nullable=False)
    window_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("capacity_window.id"), nullable=False)
    services_json: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    subtotal_minor: Mapped[int] = mapped_column(Integer, nullable=False)
    total_minor: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    price_floor_minor: Mapped[int] = mapped_column(Integer, nullable=False)
    guardrail_version: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    created_at: Mapped[datetime] = created_col()
    updated_at: Mapped[datetime] = updated_col()


class CapacityHold(Base):
    __tablename__ = "capacity_hold"
    __table_args__ = (
        enum_check("status", ("held", "committed", "released", "expired", "failed"), "status_enum"),
        Index("ix_capacity_hold_window_status_expiry", "window_id", "status", "expires_at"),
        Index("ix_capacity_hold_customer", "customer_id"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    checkout_quote_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("checkout_quote.id"), unique=True, nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("app_user.id"), nullable=False)
    window_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("capacity_window.id"), nullable=False)
    partner_reference: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    created_at: Mapped[datetime] = created_col()
    updated_at: Mapped[datetime] = updated_col()


class DeliveryBooking(Base):
    __tablename__ = "delivery_booking"
    __table_args__ = (
        enum_check("status", ("held", "committed", "released", "failed"), "status_enum"),
        UniqueConstraint("order_id", "window_id", name="uq_delivery_booking_order_window"),
        Index("ix_delivery_booking_window", "window_id", "status"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id"), nullable=False)
    window_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("capacity_window.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    partner_reference: Mapped[str | None] = mapped_column(String(128), nullable=True)
    installation_requested: Mapped[bool] = mapped_column(Boolean, nullable=False)
    haul_away_requested: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = created_col()
    updated_at: Mapped[datetime] = updated_col()


class ProcessedPartnerEvent(Base):
    __tablename__ = "processed_partner_event"
    __table_args__ = (
        UniqueConstraint("partner_name", "partner_event_id", name="uq_processed_partner_event_partner_event"),
        Index("ix_processed_partner_event_aggregate", "aggregate_type", "aggregate_id", "received_at"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    partner_name: Mapped[str] = mapped_column(String(64), nullable=False)
    partner_event_id: Mapped[str] = mapped_column(String(128), nullable=False)
    aggregate_type: Mapped[str] = mapped_column(String(64), nullable=False)
    aggregate_id: Mapped[str] = mapped_column(String(64), nullable=False)
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False)
    received_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    signature_verified: Mapped[bool] = mapped_column(Boolean, nullable=False)


class PaymentAttempt(Base):
    __tablename__ = "payment_attempt"
    __table_args__ = (
        enum_check(
            "status",
            ("authorized", "capture_pending", "captured", "capture_failed", "authorization_failed"),
            "status_enum",
        ),
        CheckConstraint("amount_minor > 0", name="amount_positive"),
        CheckConstraint("capture_event IS NULL OR capture_event IN ('dispatch', 'delivery')", name="capture_event_enum"),
        Index("ix_payment_attempt_order", "order_id", "status"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    order_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("orders.id"), nullable=True)
    provider_reference: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    amount_minor: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    capture_event: Mapped[str | None] = mapped_column(String(16), nullable=True)
    created_at: Mapped[datetime] = created_col()
    updated_at: Mapped[datetime] = updated_col()


class NotificationDelivery(Base):
    __tablename__ = "notification_delivery"
    __table_args__ = (
        enum_check("channel", ("sms", "email", "push"), "channel_enum"),
        enum_check("consent_decision", ("granted", "withdrawn", "not_found"), "consent_enum"),
        enum_check("status", ("pending", "sent", "suppressed", "retryable_failure", "failed"), "status_enum"),
        CheckConstraint("attempt_count >= 0", name="attempt_nonneg"),
        enum_check("kind", ("reminder", "eta", "delayed", "delivered"), "kind_enum"),
        Index("ix_notification_delivery_order_status", "order_id", "status", "created_at"),
        Index("ix_notification_delivery_correlation", "correlation_id"),
        Index("ix_notification_delivery_work_item", "work_item_id"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id"), nullable=False)
    work_item_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("work_item.id"), nullable=True)
    channel: Mapped[str] = mapped_column(String(16), nullable=False)
    consent_decision: Mapped[str] = mapped_column(String(16), nullable=False)
    provider_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    provider_reference: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False, default="reminder", server_default="reminder")
    body: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = created_col()
    updated_at: Mapped[datetime] = updated_col()
