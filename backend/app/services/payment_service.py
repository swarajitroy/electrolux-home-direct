"""PaymentService (FR-005 authorise, FR-011 capture). Token-only; a timeout is never reported as a confirmation."""
from __future__ import annotations

import hashlib
import uuid

from sqlalchemy.orm import Session

from app.adapters import PartnerMalformedResponse, PartnerTimeout, PartnerTimeoutError, call_with_retry
from app.adapters.psp import PspAdapter, PspDeclined
from app.config import get_settings
from app.core.errors import AppError, BadRequestError, ConflictError, NotFoundError
from app.core.timeutil import utcnow
from app.models.commerce import PaymentAttempt
from app.models.user import User
from app.repositories.payment_repository import PaymentRepository
from app.schemas.payment import PaymentAuthorizationRequest, PaymentResponse
from app.services.audit_service import AuditService
from app.services.idempotency_service import IdempotencyService
from app.services.outbox_service import OutboxService

ENDPOINT = "POST /payments/authorizations"
CAPTURABLE = ("authorized", "capture_pending", "capture_failed")


def provider_reference_for(user_id: int, quote_id: uuid.UUID, key: str) -> str:
    digest = hashlib.sha256(f"{user_id}:{quote_id}:{key}".encode()).hexdigest()[:24]
    return f"PSP-{digest}"


def to_response(attempt: PaymentAttempt) -> PaymentResponse:
    return PaymentResponse(
        id=attempt.id, status=attempt.status,
        provider_reference=attempt.provider_reference, amount_minor=attempt.amount_minor,
        currency=attempt.currency, capture_event=attempt.capture_event,
    )


class PaymentService:
    def __init__(self, db: Session, psp: PspAdapter) -> None:
        self.db = db
        self.psp = psp
        self.repo = PaymentRepository(db)
        self.audit = AuditService(db)

    # ---- FR-005 -----------------------------------------------------------------------------------------
    def authorize(
        self, body: PaymentAuthorizationRequest, user: User, idempotency_key: str, correlation_id: str
    ) -> tuple[int, PaymentResponse]:
        if not idempotency_key.strip():
            raise BadRequestError("BAD_REQUEST", "Idempotency-Key header is required")
        payload = body.model_dump(mode="json")
        payload.pop("payment_token")  # the token is never persisted, not even inside the request hash
        payload["token_sha"] = hashlib.sha256(body.payment_token.encode()).hexdigest()
        idem = IdempotencyService(self.db)
        stored = idem.lookup(str(user.id), ENDPOINT, idempotency_key, payload)
        if stored is not None:
            return stored[0], PaymentResponse(**stored[1])

        quote = self.repo.quote(body.checkout_quote_id)
        if quote is None or quote.customer_id != user.id:
            raise NotFoundError("NOT_FOUND", "Checkout quote not found")
        if quote.status != "quoted" or quote.expires_at <= utcnow():
            raise ConflictError("CONFLICT", "Checkout quote is no longer valid")
        if body.amount_minor != quote.total_minor or body.currency.upper() != quote.currency.upper():
            self.audit.record(
                action="payment.authorize", entity_type="checkout_quote", entity_id=quote.id, outcome="failure",
                correlation_id=correlation_id, actor=user, severity="warning", details={"reason": "amount_mismatch"},
            )
            self.db.commit()
            raise AppError("VALIDATION_ERROR", "Amount and currency must match the checkout quote exactly")

        reference = provider_reference_for(user.id, quote.id, idempotency_key)
        existing = self.repo.by_reference(reference)
        if existing is not None:
            if existing.status == "authorization_failed":
                raise ConflictError("PAYMENT_AUTHORIZATION_FAILED", "Payment was declined")
            response = to_response(existing)
            idem.store(str(user.id), ENDPOINT, idempotency_key, payload, 201, response.model_dump(mode="json"))
            return 201, response

        outcome = self._authorize_at_provider(body, reference)
        attempt = self.repo.add(PaymentAttempt(
            provider_reference=reference, status="authorized" if outcome == "authorized" else "authorization_failed",
            amount_minor=quote.total_minor, currency=quote.currency,
        ))
        self.audit.record(
            action="payment.authorize", entity_type="payment_attempt", entity_id=attempt.id,
            outcome="success" if outcome == "authorized" else "failure", correlation_id=correlation_id, actor=user,
            severity="info" if outcome == "authorized" else "warning",
            details={"status": attempt.status, "quote_id": str(quote.id), "amount_minor": attempt.amount_minor},
        )
        if outcome != "authorized":
            self.db.commit()
            raise ConflictError("PAYMENT_AUTHORIZATION_FAILED", "Payment was declined")
        response = to_response(attempt)
        idem.store(str(user.id), ENDPOINT, idempotency_key, payload, 201, response.model_dump(mode="json"))
        return 201, response

    def _authorize_at_provider(self, body: PaymentAuthorizationRequest, reference: str) -> str:
        """Returns 'authorized' or 'declined'. Timeouts reconcile through get_status; unresolved ones raise 503."""
        known = call_with_retry(lambda: self.psp.get_status(reference))
        if known.status == "authorized":
            return "authorized"
        if known.status == "declined":
            return "declined"
        try:
            self.psp.authorize(body.payment_token, body.amount_minor, body.currency.upper(), reference)
        except PspDeclined:
            return "declined"
        except (PartnerTimeout, PartnerMalformedResponse) as exc:
            raise PartnerTimeoutError("PARTNER_TIMEOUT", "Payment provider did not confirm; retry with the same key") from exc
        return "authorized"

    def attach_order(self, payment_id: uuid.UUID, order_id: uuid.UUID) -> PaymentAttempt:
        attempt = self._get(payment_id)
        attempt.order_id = order_id
        order = self.repo.order(order_id)
        if order is not None:
            order.payment_status = attempt.status
        self.db.flush()
        return attempt

    # ---- FR-011 -----------------------------------------------------------------------------------------
    def request_capture_for_event(
        self, order_id: uuid.UUID, event: str, correlation_id: str | None = None
    ) -> PaymentAttempt | None:
        """Server-side trigger (dispatch scan or delivery). Queues capture only when `event` is the approved one."""
        if event != get_settings().CAPTURE_EVENT:
            return None
        cid = correlation_id or str(uuid.uuid4())
        for attempt in self.repo.for_order(order_id):
            if attempt.status != "authorized":
                continue
            attempt.status = "capture_pending"
            attempt.capture_event = event
            self._sync_order(attempt)
            OutboxService(self.db).publish(
                aggregate_type="payment_attempt", aggregate_id=attempt.id, event_type="payment.capture_requested",
                payload={"payment_id": str(attempt.id), "order_id": str(order_id), "event": event}, correlation_id=cid,
            )
            self.audit.record(
                action="payment.capture_requested", entity_type="payment_attempt", entity_id=attempt.id,
                outcome="success", correlation_id=cid, actor_role="system", details={"event": event},
            )
            return attempt
        return None

    def capture(
        self, payment_id: uuid.UUID, correlation_id: str, event: str | None = None, actor: User | None = None
    ) -> PaymentResponse:
        attempt = self._get(payment_id)
        approved = get_settings().CAPTURE_EVENT
        if (event or approved) != approved:
            raise ConflictError("CONFLICT", "Capture event does not match the approved capture event")
        if attempt.status == "captured":
            return to_response(attempt)  # idempotent
        if attempt.status not in CAPTURABLE:
            raise ConflictError("CONFLICT", "Payment is not in a capturable state")
        attempt.status = "capture_pending"
        attempt.capture_event = approved
        self.db.flush()
        try:
            status = self.psp.get_status(attempt.provider_reference).status
            if status != "captured":
                self.psp.capture(attempt.provider_reference, attempt.amount_minor, attempt.currency)
            attempt.status = "captured"
        except PspDeclined:
            attempt.status = "capture_failed"
        except (PartnerTimeout, PartnerMalformedResponse) as exc:
            self.db.commit()  # stays capture_pending; the next attempt reconciles through get_status
            raise PartnerTimeoutError("PARTNER_TIMEOUT", "Payment provider did not confirm the capture") from exc
        self._sync_order(attempt)
        self.audit.record(
            action="payment.capture", entity_type="payment_attempt", entity_id=attempt.id,
            outcome="success" if attempt.status == "captured" else "failure", correlation_id=correlation_id,
            actor=actor, actor_role=None if actor else "system", severity="info" if attempt.status == "captured" else "warning",
            details={"status": attempt.status, "event": approved},
        )
        if attempt.status == "captured" and attempt.order_id is not None:
            OutboxService(self.db).publish(
                aggregate_type="payment_attempt", aggregate_id=attempt.id, event_type="payment.captured",
                payload={"payment_id": str(attempt.id), "order_id": str(attempt.order_id)}, correlation_id=correlation_id,
            )
        return to_response(attempt)

    def _get(self, payment_id: uuid.UUID) -> PaymentAttempt:
        attempt = self.repo.get(payment_id)
        if attempt is None:
            raise NotFoundError("NOT_FOUND", "Payment not found")
        return attempt

    def _sync_order(self, attempt: PaymentAttempt) -> None:
        if attempt.order_id is not None:
            order = self.repo.order(attempt.order_id)
            if order is not None:
                order.payment_status = attempt.status


class PaymentCaptureTrigger:
    """Entry point for TASK-10 (dispatch) and TASK-11 (delivery): call inside the business transaction."""

    def __init__(self, db: Session, psp: PspAdapter) -> None:
        self.service = PaymentService(db, psp)

    def request_capture_for_event(self, order_id: uuid.UUID, event: str, correlation_id: str | None = None) -> bool:
        return self.service.request_capture_for_event(order_id, event, correlation_id) is not None
