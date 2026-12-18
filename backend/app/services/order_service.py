"""OrderService / OrderCompositionService (FR-006): one transaction creates the order from a valid quote and payment."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.adapters import call_with_retry
from app.adapters.pim import PimAdapter
from app.adapters.tms_capacity import TmsCapacityAdapter
from app.core.errors import AppError, BadRequestError, ConflictError, NotFoundError, PermissionDeniedError
from app.core.logging import get_logger
from app.core.timeutil import utcnow
from app.models.commerce import DeliveryBooking, Order, OrderLine
from app.models.user import User
from app.repositories.booking_repository import BookingRepository
from app.repositories.order_repository import OrderRepository
from app.schemas.order import (
    BookingOut,
    DamageCaseRef,
    FitResultOut,
    OrderCreateRequest,
    OrderDetail,
    OrderItem,
    OrderListResponse,
    OrderSummary,
    TimelineEvent,
)
from app.services.audit_service import AuditService
from app.services.idempotency_service import IdempotencyService
from app.services.outbox_service import OutboxService

ENDPOINT = "POST /orders"
STAFF_ROLES = ("crew", "care", "admin")
log = get_logger(__name__)


def new_reference() -> str:
    return f"HD-{uuid.uuid4().hex[:10].upper()}"


class OrderCompositionService:
    def __init__(self, db: Session, pim: PimAdapter, tms: TmsCapacityAdapter) -> None:
        self.db = db
        self.pim = pim
        self.tms = tms
        self.repo = OrderRepository(db)
        self.bookings = BookingRepository(db)
        self.audit = AuditService(db)

    # ---- create ----------------------------------------------------------------------------------
    def create(
        self, body: OrderCreateRequest, user: User, idempotency_key: str, correlation_id: str
    ) -> tuple[int, dict[str, Any]]:
        if not idempotency_key.strip():
            raise BadRequestError("BAD_REQUEST", "Idempotency-Key header is required")
        payload = body.model_dump(mode="json")
        idem = IdempotencyService(self.db)
        stored = idem.lookup(str(user.id), ENDPOINT, idempotency_key, payload)
        if stored is not None:
            return stored

        from app.models.commerce import CheckoutQuote  # local: keeps the module graph flat

        quote = self.db.get(CheckoutQuote, body.checkout_quote_id)
        if quote is None or quote.customer_id != user.id:
            raise NotFoundError("NOT_FOUND", "Checkout quote not found")
        now = utcnow()
        if quote.status != "quoted":
            raise ConflictError("CONFLICT", "Checkout quote has already been used or is no longer valid")
        if quote.expires_at <= now:
            raise ConflictError("CONFLICT", "Checkout quote has expired")

        payment = self.repo.payment(body.payment_id)
        if payment is None or not self._payment_belongs(payment.id, user, quote.id):
            raise NotFoundError("NOT_FOUND", "Payment authorization not found")
        if payment.status != "authorized" or payment.order_id is not None:
            raise ConflictError("CONFLICT", "Payment is not an unused authorization")
        if payment.amount_minor != quote.total_minor or payment.currency.upper() != quote.currency.upper():
            raise AppError("VALIDATION_ERROR", "Authorised amount must equal the quote total")

        hold = self.bookings.hold_for_quote(quote.id)
        if hold is None or hold.status != "held" or hold.expires_at <= now:
            raise ConflictError("CAPACITY_UNAVAILABLE", "The capacity hold is no longer live")

        category = self._category(quote.sku, quote.market, correlation_id)
        services = quote.services_json
        fit_id = services.get("fit_check_id")
        fit = self.repo.fit(uuid.UUID(fit_id)) if fit_id else None
        if fit is not None and fit.customer_id != user.id:
            raise PermissionDeniedError("FORBIDDEN", "Fit check belongs to another customer")
        amounts = services.get("amounts", {})

        try:
            order = Order(
                id=uuid.uuid4(), reference=new_reference(), customer_id=user.id, status="created", market=quote.market,
                total_minor=quote.total_minor, currency=quote.currency, payment_status=payment.status,
            )
            self.db.add(order)
            self.db.flush()
            line = OrderLine(
                id=uuid.uuid4(), order_id=order.id, sku=quote.sku, category=category,
                price_minor=int(amounts.get("appliance_minor", quote.subtotal_minor)),
            )
            self.db.add(line)
            self.db.flush()
            if fit is not None and fit.order_line_id is None:
                fit.order_line_id = line.id
            payment.order_id = order.id
            quote.status = "consumed"
            hold.status = "committed"
            self.db.add(DeliveryBooking(
                id=uuid.uuid4(), order_id=order.id, window_id=hold.window_id, status="held",
                partner_reference=hold.partner_reference,
                installation_requested=bool(services.get("installation")),
                haul_away_requested=bool(services.get("haul_away")),
            ))
            self.audit.record(
                action="order.created", entity_type="order", entity_id=order.id, outcome="success",
                correlation_id=correlation_id, actor=user,
                details={"reference": order.reference, "quote_id": str(quote.id), "payment_id": str(payment.id)},
            )
            OutboxService(self.db).publish(
                aggregate_type="order", aggregate_id=order.id, event_type="order.created",
                payload={"order_id": str(order.id), "reference": order.reference}, correlation_id=correlation_id,
            )
            result = self.detail(order, user).model_dump(mode="json")
            idem.store(str(user.id), ENDPOINT, idempotency_key, payload, 201, result)
            self.db.commit()
        except AppError:
            self.db.rollback()
            raise
        except Exception as exc:
            self.db.rollback()
            self._compensate(hold.id, hold.partner_reference, user, quote.id, correlation_id)
            raise AppError("INTERNAL_ERROR", "Order could not be saved; the hold was released") from exc
        return 201, result

    def _payment_belongs(self, payment_id: uuid.UUID, user: User, quote_id: uuid.UUID) -> bool:
        from sqlalchemy import select

        from app.models.platform import AuditLog

        rows = self.db.scalars(select(AuditLog).where(
            AuditLog.action == "payment.authorize", AuditLog.entity_id == str(payment_id), AuditLog.actor_id == str(user.id)
        ))
        return any((r.details_json or {}).get("quote_id") == str(quote_id) for r in rows)

    def _category(self, sku: str, market: str, correlation_id: str) -> str:
        products = call_with_retry(lambda: self.pim.list_products(market, correlation_id))
        return next((p.category for p in products if p.sku == sku), "appliance")

    def _compensate(
        self, hold_id: uuid.UUID, partner_reference: str, user: User, quote_id: uuid.UUID, correlation_id: str
    ) -> None:
        """Commit failed: free the partner hold and flag the quote for reconciliation (best effort)."""
        from app.models.commerce import CapacityHold

        try:
            self.tms.release(partner_reference, correlation_id)
            hold = self.db.get(CapacityHold, hold_id)
            if hold is not None and hold.status == "held":
                hold.status = "released"
            self.audit.record(
                action="order.create_failed", entity_type="checkout_quote", entity_id=quote_id, outcome="failure",
                severity="critical", correlation_id=correlation_id, actor=user,
                details={"reconciliation_required": True, "hold_released": True},
            )
            self.db.commit()
        except Exception:  # noqa: BLE001 - reconciliation must never mask the original failure
            self.db.rollback()
            log.error("order_compensation_failed", quote_id=str(quote_id))

    # ---- reads -----------------------------------------------------------------------------------
    def _authorise(self, order: Order, user: User) -> None:
        if user.role not in STAFF_ROLES and order.customer_id != user.id:
            raise PermissionDeniedError("FORBIDDEN", "Order belongs to another customer")

    def list_orders(self, user: User, limit: int, offset: int) -> OrderListResponse:
        rows, total = self.repo.list_page(None if user.role in STAFF_ROLES else user.id, limit, offset)
        return OrderListResponse(items=[self.summary(o) for o in rows], total=total)

    def get(self, order_id: uuid.UUID, user: User) -> OrderDetail:
        order = self.repo.get(order_id)
        if order is None:
            raise NotFoundError("NOT_FOUND", "Order not found")
        self._authorise(order, user)
        return self.detail(order, user)

    @staticmethod
    def summary(order: Order) -> OrderSummary:
        return OrderSummary(
            id=order.id, reference=order.reference, status=order.status, payment_status=order.payment_status,
            total_minor=order.total_minor, currency=order.currency, created_at=order.created_at,
        )

    def booking_out(self, order_id: uuid.UUID) -> BookingOut | None:
        booking = self.bookings.for_order(order_id)
        if booking is None:
            return None
        window = self.bookings.window(booking.window_id)
        return BookingOut(
            id=booking.id, status=booking.status, window_id=booking.window_id,
            starts_at=window.starts_at if window else None, ends_at=window.ends_at if window else None,
            partner_reference=booking.partner_reference,
            installation_requested=booking.installation_requested, haul_away_requested=booking.haul_away_requested,
        )

    def detail(self, order: Order, user: User) -> OrderDetail:
        lines = self.repo.lines(order.id)
        items = [
            OrderItem(order_line_id=ln.id, sku=ln.sku, category=ln.category, price_minor=ln.price_minor,
                      serial_number=ln.serial_number)
            for ln in lines
        ]
        booking = self.booking_out(order.id)
        fit = self.repo.fit_for_lines([ln.id for ln in lines])
        cases = self.repo.damage_cases([ln.id for ln in lines])
        return OrderDetail(
            **self.summary(order).model_dump(),
            booking=booking,
            services={
                "installation": bool(booking and booking.installation_requested),
                "haul_away": bool(booking and booking.haul_away_requested),
            },
            item=items[0] if items else None,
            items=items,
            fit_result=FitResultOut(id=fit.id, result=fit.result) if fit else None,
            timeline=self.timeline(order),
            damage_cases=[DamageCaseRef(id=c.id, reference=c.reference, status=c.status) for c in cases],
        )

    def timeline(self, order: Order) -> list[TimelineEvent]:
        payments = self.repo.payments_for(order.id)
        events: list[tuple[datetime, TimelineEvent]] = []
        for a in self.repo.audit_rows(order, [p.id for p in payments]):
            events.append((a.occurred_at, TimelineEvent(kind="audit", name=a.action, occurred_at=a.occurred_at)))
        for o in self.repo.outbox_rows(order.id):
            events.append((o.occurred_at, TimelineEvent(kind="event", name=o.event_type, occurred_at=o.occurred_at)))
        events.sort(key=lambda pair: pair[0])
        return [e for _, e in events]
