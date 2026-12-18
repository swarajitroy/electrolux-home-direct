"""ReservationService (FR-007): commit capacity at the partner, decrement the window with a guarded UPDATE."""
from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.adapters import PartnerTimeoutError, call_with_retry
from app.adapters.tms_capacity import TmsCapacityAdapter
from app.core.errors import BadRequestError, ConflictError, NotFoundError, PermissionDeniedError
from app.models.user import User
from app.repositories.booking_repository import BookingRepository
from app.repositories.order_repository import OrderRepository
from app.schemas.order import BookingOut, ReservationResponse
from app.services.audit_service import AuditService
from app.services.idempotency_service import IdempotencyService
from app.services.outbox_service import OutboxService

STAFF = ("care", "admin")


class ReservationService:
    def __init__(self, db: Session, tms: TmsCapacityAdapter) -> None:
        self.db = db
        self.tms = tms
        self.orders = OrderRepository(db)
        self.bookings = BookingRepository(db)
        self.audit = AuditService(db)

    def reserve(self, order_id: uuid.UUID, user: User, idempotency_key: str, correlation_id: str) -> tuple[int, dict[str, Any]]:
        if not idempotency_key.strip():
            raise BadRequestError("BAD_REQUEST", "Idempotency-Key header is required")
        endpoint = f"POST /orders/{order_id}/capacity-reservations"
        payload = {"order_id": str(order_id)}
        idem = IdempotencyService(self.db)
        stored = idem.lookup(str(user.id), endpoint, idempotency_key, payload)
        if stored is not None:
            return stored

        order = self.orders.get(order_id)
        if order is None:
            raise NotFoundError("NOT_FOUND", "Order not found")
        if user.role not in STAFF and order.customer_id != user.id:
            raise PermissionDeniedError("FORBIDDEN", "Order belongs to another customer")
        if order.status != "created":
            raise ConflictError("CONFLICT", "Capacity can only be reserved for a newly created order")
        booking = self.bookings.for_order(order.id)
        if booking is None or booking.status not in ("held", "failed"):
            raise ConflictError("CONFLICT", "Order has no delivery booking to reserve")

        try:
            reference = call_with_retry(
                lambda: self.tms.commit(str(booking.window_id), order.reference, booking.partner_reference, correlation_id)
            )
        except PartnerTimeoutError:
            self._fail(order.id, booking.id, user, correlation_id, "partner_timeout")
            raise
        if reference is None:
            self._fail(order.id, booking.id, user, correlation_id, "partner_refused")
            raise ConflictError("CAPACITY_UNAVAILABLE", "The delivery partner could not commit this window")

        if not self.bookings.decrement_capacity(booking.window_id):
            self.db.rollback()
            self._fail(order.id, booking.id, user, correlation_id, "no_capacity_left")
            self._release_quietly(reference, correlation_id)
            raise ConflictError("CAPACITY_UNAVAILABLE", "No capacity is left in this delivery window")

        booking.status = "committed"
        booking.partner_reference = reference
        order.status = "capacity_reserved"
        window = self.bookings.window(booking.window_id)
        self.audit.record(
            action="capacity.reserved", entity_type="order", entity_id=order.id, outcome="success",
            correlation_id=correlation_id, actor=user, details={"window_id": str(booking.window_id)},
        )
        OutboxService(self.db).publish(
            aggregate_type="order", aggregate_id=order.id, event_type="capacity.reserved",
            payload={"order_id": str(order.id), "window_id": str(booking.window_id)}, correlation_id=correlation_id,
        )
        body = ReservationResponse(
            order_id=order.id, order_status=order.status,
            booking=BookingOut(
                id=booking.id, status=booking.status, window_id=booking.window_id,
                starts_at=window.starts_at if window else None, ends_at=window.ends_at if window else None,
                partner_reference=booking.partner_reference,
                installation_requested=booking.installation_requested, haul_away_requested=booking.haul_away_requested,
            ),
        ).model_dump(mode="json")
        idem.store(str(user.id), endpoint, idempotency_key, payload, 201, body)
        self.db.commit()
        return 201, body

    def _fail(self, order_id: uuid.UUID, booking_id: uuid.UUID, user: User, correlation_id: str, reason: str) -> None:
        """Booking -> failed; the order stays `created` and no delivery promise is made."""
        from app.models.commerce import DeliveryBooking

        booking = self.db.get(DeliveryBooking, booking_id)
        if booking is not None:
            booking.status = "failed"
        self.audit.record(
            action="capacity.reservation_failed", entity_type="order", entity_id=order_id, outcome="failure",
            severity="warning", correlation_id=correlation_id, actor=user, details={"reason": reason},
        )
        self.db.commit()

    def _release_quietly(self, reference: str, correlation_id: str) -> None:
        try:
            self.tms.release(reference, correlation_id)
        except Exception:  # noqa: BLE001 - best effort; the booking is already failed
            return
