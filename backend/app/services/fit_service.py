"""FR-003 fit check: a deterministic rule over cut-out vs product dimensions plus access factors.

The result is advisory. It is stored and returned but never blocks a purchase or an order.
"""
from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.adapters import call_with_retry
from app.adapters.pim import PimAdapter, PimProduct
from app.config import get_settings
from app.core.errors import NotFoundError, PermissionDeniedError
from app.models.commerce import FitCheck
from app.models.user import User
from app.repositories.fit_repository import FitRepository
from app.schemas.fit import FitCheckRequest, FitCheckResponse
from app.services.audit_service import AuditService


def evaluate_fit(product: PimProduct, req: FitCheckRequest) -> tuple[str, list[str]]:
    """Return (result, reasons). does_not_fit beats fits_with_kit beats fits."""
    settings = get_settings()
    blockers: list[str] = []
    kit: list[str] = []
    need = product.cutout_mm
    given = {"width": req.cutout_width_mm, "height": req.cutout_height_mm, "depth": req.cutout_depth_mm}
    for dim, required in need.items():
        if given.get(dim, 0) < required:
            blockers.append(f"cutout_{dim}_too_small")
    if req.doorway_width_mm is not None:
        widest = max(need.get("width", 0), need.get("depth", 0))
        narrowest = min(need.get("width", 0), need.get("depth", 0)) or widest
        if req.doorway_width_mm < narrowest:
            blockers.append("doorway_too_narrow")
        elif req.doorway_width_mm < narrowest + settings.FIT_DOORWAY_MARGIN_MM:
            kit.append("doorway_tight")
    if not req.door_swing_clear:
        kit.append("door_swing_blocked")
    if req.ventilation_gap_mm is not None and req.ventilation_gap_mm < settings.FIT_VENTILATION_MIN_MM:
        kit.append("ventilation_gap_small")
    if req.has_stairs and not req.has_lift:
        kit.append("stairs_without_lift")
    if blockers:
        return "does_not_fit", blockers + kit
    if kit:
        return "fits_with_kit", kit
    return "fits", []


class FitService:
    def __init__(self, db: Session, pim: PimAdapter) -> None:
        self.db = db
        self.pim = pim
        self.repo = FitRepository(db)

    def check(self, req: FitCheckRequest, user: User, correlation_id: str) -> FitCheckResponse:
        settings = get_settings()
        products = call_with_retry(lambda: self.pim.list_products(settings.MARKET, correlation_id))
        product = next((p for p in products if p.sku == req.sku), None)
        if product is None:
            raise NotFoundError("NOT_FOUND", "Unknown product")
        existing: FitCheck | None = None
        if req.order_line_id is not None:
            found = self.repo.get_owned_line(req.order_line_id)
            if found is None:
                raise NotFoundError("NOT_FOUND", "Order line not found")
            if found[1].customer_id != user.id:
                raise PermissionDeniedError("FORBIDDEN", "Order line belongs to another customer")
            existing = self.repo.for_line(req.order_line_id)
        result, reasons = evaluate_fit(product, req)
        measurements = req.model_dump(mode="json", exclude={"sku", "order_line_id", "method"})
        if existing is not None:
            existing.method = req.method
            existing.sku = req.sku
            existing.measurements_json = measurements
            existing.result = result
            row = existing
            self.db.flush()
        else:
            row = self.repo.add(
                FitCheck(
                    id=uuid.uuid4(), order_line_id=req.order_line_id, sku=req.sku, customer_id=user.id,
                    method=req.method, measurements_json=measurements, result=result,
                )
            )
        AuditService(self.db).record(
            action="fit_check.recorded", entity_type="fit_check", entity_id=row.id, outcome="success",
            correlation_id=correlation_id, actor=user, details={"sku": req.sku, "result": result},
        )
        return FitCheckResponse(
            id=row.id, sku=row.sku, order_line_id=row.order_line_id, method=row.method,
            result=result,
            reasons=reasons, measurements=dict(row.measurements_json), created_at=row.created_at,
        )
