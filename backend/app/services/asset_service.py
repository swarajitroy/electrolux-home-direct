"""FR-010: asset registration work and the read view with the read-only service-management reference."""
from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.adapters import PartnerTimeout
from app.adapters.asset_registration import AssetRegistrationAdapter, AssetRegistrationRejected
from app.adapters.service_management import (
    MAX_ATTEMPTS,
    ServiceManagementAdapter,
    ServiceManagementProtocolError,
    ServiceManagementRejected,
    ServiceManagementUnavailable,
)
from app.core.errors import NotFoundError, PermissionDeniedError
from app.core.logging import get_logger
from app.models.fulfilment import Asset
from app.models.user import User
from app.repositories.asset_repository import AssetRepository
from app.schemas.asset import AssetOut, AssetResponse, ServiceReference
from app.services.audit_service import AuditService
from app.services.outbox_service import OutboxService

UNAVAILABLE = ServiceReference(status="unavailable", code="SERVICE_MANAGEMENT_UNAVAILABLE")
log = get_logger("asset")


def customer_reference(customer_id: int) -> str:
    return f"CUST-{customer_id:06d}"


class AssetService:
    def __init__(
        self, db: Session, registry: AssetRegistrationAdapter | None = None, service_mgmt: ServiceManagementAdapter | None = None
    ) -> None:
        self.db = db
        self.registry = registry
        self.service_mgmt = service_mgmt
        self.repo = AssetRepository(db)
        self.audit = AuditService(db)

    # ---- work handler ----------------------------------------------------------------------------------
    def register(self, asset_id: uuid.UUID, correlation_id: str) -> Asset:
        """Register one pending asset. A timeout propagates so the work queue retries; a refusal is final."""
        assert self.registry is not None
        asset = self.repo.asset(asset_id)
        if asset is None:
            raise NotFoundError("NOT_FOUND", "Asset not found")
        if asset.registration_status == "registered":
            return asset
        try:
            ref = self.registry.register(
                asset.serial_number, asset.product_sku, customer_reference(asset.customer_id), correlation_id
            )
        except PartnerTimeout:
            raise
        except AssetRegistrationRejected:
            asset.registration_status = "registration_failed"
            self.audit.record(
                action="asset.registration_failed", entity_type="asset", entity_id=asset.id, outcome="failure",
                correlation_id=correlation_id, severity="critical", actor_role="system",
                details={"alert": "asset_registration_failed", "serial_number": asset.serial_number},
            )
            self.db.flush()
            return asset
        asset.registration_status = "registered"
        self.audit.record(
            action="asset.registered", entity_type="asset", entity_id=asset.id, outcome="success",
            correlation_id=correlation_id, actor_role="system", details={"registry_reference": ref},
        )
        OutboxService(self.db).publish(
            aggregate_type="asset", aggregate_id=asset.id, event_type="asset.registered",
            payload={"asset_id": str(asset.id), "serial_number": asset.serial_number}, correlation_id=correlation_id,
        )
        self.db.flush()
        return asset

    # ---- read ------------------------------------------------------------------------------------------
    def read(self, order_id: uuid.UUID, user: User, correlation_id: str) -> AssetResponse:
        order = self.repo.order(order_id)
        if order is None:
            raise NotFoundError("NOT_FOUND", "Order not found")
        if user.role == "customer" and order.customer_id != user.id:
            raise PermissionDeniedError("FORBIDDEN", "Not your order")
        asset = None
        for line in self.repo.lines(order.id):
            asset = self.repo.asset_for_line(line.id)
            if asset is not None:
                break
        if asset is None:
            raise NotFoundError("NOT_FOUND", "No asset registered for this order")
        out = AssetOut(
            id=asset.id, serial_number=asset.serial_number, product_sku=asset.product_sku,
            registration_source="Home Direct order", registration_status=asset.registration_status,
            customer_reference=customer_reference(asset.customer_id), order_reference=order.reference,
        )
        return AssetResponse(asset=out, service_reference=self.service_reference(order.reference, correlation_id))

    def service_reference(self, order_reference: str, correlation_id: str) -> ServiceReference:
        """Read-only lookup, 2 s per attempt, max 2 attempts. Any failure degrades to `unavailable`; nothing is written."""
        assert self.service_mgmt is not None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                found = self.service_mgmt.lookup(order_reference, correlation_id)
            except (PartnerTimeout, ServiceManagementUnavailable):
                log.warning("service_management_retryable", attempt=attempt)
                continue
            except (ServiceManagementRejected, ServiceManagementProtocolError) as exc:
                log.warning("service_management_failed", error=type(exc).__name__)
                return UNAVAILABLE
            if found:
                return ServiceReference(status="found", code="SERVICE_REFERENCE_FOUND")
            return ServiceReference(status="absent", code="SERVICE_REFERENCE_ABSENT")
        return UNAVAILABLE
