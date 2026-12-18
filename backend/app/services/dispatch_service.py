"""FR-009: dispatch scan of a serial number."""
from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.adapters.asset_registration import AssetRegistrationAdapter, serial_format_valid
from app.adapters.psp import PspAdapter
from app.core.errors import AppError, ConflictError, NotFoundError
from app.core.timeutil import utcnow
from app.models.commerce import Order
from app.models.fulfilment import Asset
from app.models.user import User
from app.repositories.asset_repository import AssetRepository
from app.schemas.dispatch import DispatchRequest, DispatchResponse
from app.services.audit_service import AuditService
from app.services.outbox_service import OutboxService
from app.services.payment_service import PaymentCaptureTrigger
from app.services.work_queue_service import WorkQueueService

DISPATCH_EVENT = "dispatch"


class DispatchService:
    def __init__(self, db: Session, registry: AssetRegistrationAdapter, psp: PspAdapter) -> None:
        self.db = db
        self.registry = registry
        self.psp = psp
        self.repo = AssetRepository(db)
        self.audit = AuditService(db)

    def _mismatch(self, user: User, order_id: uuid.UUID, serial: str, reason: str, correlation_id: str) -> AppError:
        self.db.rollback()
        self.audit.record(
            action="dispatch.serial_mismatch", entity_type="orders", entity_id=order_id, outcome="failure",
            correlation_id=correlation_id, severity="security", actor=user, details={"reason": reason, "serial_number": serial},
        )
        self.db.commit()
        return ConflictError("SERIAL_MISMATCH", "Serial number does not match this order line")

    def scan(self, order_id: uuid.UUID, body: DispatchRequest, user: User, correlation_id: str) -> DispatchResponse:
        order = self.repo.order(order_id)
        if order is None:
            raise NotFoundError("NOT_FOUND", "Order not found")
        lines = self.repo.lines(order.id)
        if body.order_line_id is not None:
            line = next((x for x in lines if x.id == body.order_line_id), None)
            if line is None:
                raise self._mismatch(user, order.id, body.serial_number, "line_not_on_order", correlation_id)
        elif lines:
            line = lines[0]
        else:
            raise NotFoundError("NOT_FOUND", "Order has no lines")
        serial = body.serial_number.strip()
        if not serial_format_valid(serial):
            raise AppError("VALIDATION_ERROR", "Serial number format is not valid")

        existing = self.repo.asset_for_line(line.id)
        if line.serial_number == serial and existing is not None:
            return self._response(order.reference, order, line.id, existing, capture=False, replay=True)
        if line.serial_number is not None and line.serial_number != serial:
            raise self._mismatch(user, order.id, serial, "line_has_other_serial", correlation_id)
        other = self.repo.line_by_serial(serial)
        if other is not None and other.id != line.id:
            raise self._mismatch(user, order.id, serial, "serial_on_other_line", correlation_id)
        expected = self.registry.expected_order_reference(serial)
        if expected is not None and expected != order.reference:
            raise self._mismatch(user, order.id, serial, "serial_assigned_to_other_order", correlation_id)
        if order.status != "job_sheet_issued":
            raise ConflictError("CONFLICT", "Order is not ready for dispatch")

        line.serial_number = serial
        line.updated_at = utcnow()
        order.status = "dispatched"
        order.updated_at = utcnow()
        asset = Asset(
            id=uuid.uuid4(), order_line_id=line.id, customer_id=order.customer_id, serial_number=serial,
            product_sku=line.sku, registration_source="d2c", registration_status="registration_pending",
        )
        self.db.add(asset)
        self.db.flush()
        self.audit.record(
            action="order.dispatched", entity_type="orders", entity_id=order.id, outcome="success",
            correlation_id=correlation_id, actor=user, details={"serial_number": serial, "order_line_id": str(line.id)},
        )
        OutboxService(self.db).publish(
            aggregate_type="orders", aggregate_id=order.id, event_type="order.dispatched",
            payload={"order_id": str(order.id), "order_reference": order.reference, "serial_number": serial},
            correlation_id=correlation_id,
        )
        WorkQueueService(self.db).enqueue("asset_registration", {"asset_id": str(asset.id)})
        capture = PaymentCaptureTrigger(self.db, self.psp).request_capture_for_event(order.id, DISPATCH_EVENT, correlation_id)
        self.db.commit()
        return self._response(order.reference, order, line.id, asset, capture=capture, replay=False)

    @staticmethod
    def _response(
        reference: str, order: Order, line_id: uuid.UUID, asset: Asset, capture: bool, replay: bool
    ) -> DispatchResponse:
        return DispatchResponse(
            order_id=order.id, order_reference=reference, order_status=order.status,
            order_line_id=line_id, serial_number=asset.serial_number, asset_id=asset.id,
            asset_registration_status=asset.registration_status, capture_requested=capture, idempotent_replay=replay,
        )
