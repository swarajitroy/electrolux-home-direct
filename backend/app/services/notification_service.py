"""FR-012: appointment reminder / ETA / delay messages. Work-handler driven; no customer command endpoint.

Templates carry the order reference and the window/ETA only: never crew names or phone numbers.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy.orm import Session

from app.adapters.consent import ConsentAdapter
from app.adapters.messaging import MessagingAdapter, MessagingTerminalError, MessagingTransientError
from app.config import get_settings
from app.core.logging import get_logger
from app.core.timeutil import utcnow
from app.models.commerce import NotificationDelivery
from app.models.platform import WorkItem
from app.repositories.notification_repository import NotificationRepository
from app.services.audit_service import AuditService
from app.services.work_queue_service import WorkQueueService

KINDS = ("reminder", "eta", "delayed", "delivered")
DEFAULT_CHANNEL = "sms"
BACKOFF_BASE_SECONDS = 30


def _fmt(value: datetime) -> str:
    return value.strftime("%d %b %Y %H:%M UTC")


COLLECTION_WORDING = {
    "collected": "Your old appliance was collected.",
    "declined": "Collection of your old appliance was declined.",
    "exceptioned": "Collection of your old appliance could not be completed; our care team will review it.",
    "not_requested": "Old appliance collection was not requested.",
}


def render_body(
    kind: str, order_reference: str, starts_at: datetime | None, ends_at: datetime | None,
    collection_status: str | None = None,
) -> str:
    window = f"{_fmt(starts_at)} to {_fmt(ends_at)}" if starts_at and ends_at else "to be confirmed"
    if kind == "reminder":
        return f"Reminder: your delivery for order {order_reference} is booked for {window}."
    if kind == "eta":
        return f"Your delivery for order {order_reference} is on its way. Expected arrival window: {window}."
    if kind == "delayed":
        return f"Your delivery for order {order_reference} is running late. Updated window: {window}."
    wording = COLLECTION_WORDING.get(collection_status or "not_requested", COLLECTION_WORDING["not_requested"])
    return f"Your appliance was delivered (order {order_reference}). {wording} Welcome to My Appliances."


def backoff_seconds(attempt: int) -> int:
    return BACKOFF_BASE_SECONDS * (2 ** max(attempt - 1, 0))


class NotificationService:
    def __init__(self, db: Session, consent: ConsentAdapter, messaging: MessagingAdapter) -> None:
        self.db = db
        self.consent = consent
        self.messaging = messaging
        self.repo = NotificationRepository(db)

    @staticmethod
    def enqueue(
        db: Session, order_id: uuid.UUID, kind: str, correlation_id: str, collection_status: str | None = None
    ) -> WorkItem:
        if kind not in KINDS:
            raise ValueError(f"unknown notification kind {kind}")
        payload = {"order_id": str(order_id), "kind": kind, "correlation_id": correlation_id}
        if collection_status is not None:
            payload["collection_status"] = collection_status
        return WorkQueueService(db).enqueue("notification_delivery", payload)

    def deliver(self, item: WorkItem) -> NotificationDelivery | None:
        """Handle one work item. Commits its own state; re-raises transient failures so the queue retries."""
        payload = item.payload_json
        order = self.repo.order(uuid.UUID(str(payload["order_id"])))
        if order is None:
            return None
        kind = str(payload["kind"])
        correlation = str(payload.get("correlation_id") or f"work-{item.id}")
        delivery = self.repo.for_work_item(item.id)
        if delivery is not None and delivery.status in ("sent", "suppressed", "failed"):
            return delivery  # redelivered work item: never send twice
        window = self.repo.window_for_order(order.id)
        body = render_body(kind, order.reference, window.starts_at if window else None, window.ends_at if window else None,
                           payload.get("collection_status"))
        decision = self.consent.get_consent(order.customer_id, DEFAULT_CHANNEL)
        if delivery is None:
            delivery = NotificationDelivery(
                order_id=order.id, work_item_id=item.id, channel=DEFAULT_CHANNEL, consent_decision=decision,
                status="pending", attempt_count=0, correlation_id=correlation, kind=kind, body=body,
            )
            self.db.add(delivery)
        delivery.consent_decision = decision
        if decision != "granted":
            delivery.status = "suppressed"
            delivery.error_code = f"CONSENT_{decision.upper()}"
            delivery.body = body
            self._audit(delivery, "suppressed")
            self.db.commit()
            return delivery

        delivery.attempt_count += 1
        delivery.updated_at = utcnow()
        try:
            result = self.messaging.send(
                customer_id=order.customer_id, channel=delivery.channel, body=body, order_reference=order.reference
            )
        except MessagingTerminalError as exc:
            delivery.status, delivery.error_code = "failed", exc.code
            self._audit(delivery, "failed")
            self.db.commit()
            return delivery
        except MessagingTransientError as exc:
            delivery.error_code = exc.code
            exhausted = item.attempt_count >= get_settings().WORK_MAX_ATTEMPTS
            delivery.status = "failed" if exhausted else "retryable_failure"
            get_logger("notification").warning(
                "notification_transient_failure", attempt=delivery.attempt_count,
                retry_in_seconds=None if exhausted else backoff_seconds(delivery.attempt_count),
            )
            self._audit(delivery, delivery.status)
            self.db.commit()
            raise
        delivery.status = "sent"
        delivery.error_code = None
        delivery.provider_name = result.provider_name
        delivery.provider_reference = result.provider_reference
        self._audit(delivery, "sent")
        self.db.commit()
        return delivery

    def _audit(self, delivery: NotificationDelivery, outcome: str) -> None:
        self.db.flush()
        AuditService(self.db).record(
            action="notification.delivery", entity_type="notification_delivery", entity_id=delivery.id,
            outcome=outcome, correlation_id=delivery.correlation_id, actor_role="system",
            severity="warning" if outcome in ("failed", "retryable_failure") else "info",
            details={"kind": delivery.kind, "channel": delivery.channel, "consent": delivery.consent_decision,
                     "attempts": delivery.attempt_count, "error_code": delivery.error_code},
        )
