"""Data-rights workflow (access/correction/export/deletion) and user anonymisation."""
from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.errors import BadRequestError, NotFoundError
from app.core.timeutil import utcnow
from app.models.commerce import Order
from app.models.platform import DataRightsRequest
from app.models.user import User
from app.services.audit_service import AuditService
from app.services.auth_service import AuthService

REQUEST_TYPES = ("access", "correction", "export", "deletion")


class DataRightsService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.audit = AuditService(db)

    def submit(self, customer: User, request_type: str, correlation_id: str) -> DataRightsRequest:
        if request_type not in REQUEST_TYPES:
            raise BadRequestError("BAD_REQUEST", "unknown data-rights request type")
        now = utcnow()
        req = DataRightsRequest(
            customer_id=customer.id, request_type=request_type, status="submitted",
            due_at=now + timedelta(days=get_settings().STATUTORY_PERIOD_DAYS),
        )
        self.db.add(req)
        self.db.flush()
        self.audit.record(
            action="data_rights.submit", entity_type="data_rights_request", entity_id=req.id, outcome="success",
            correlation_id=correlation_id, actor=customer, details={"type": request_type},
        )
        self.db.commit()
        return req

    def _get(self, request_id: uuid.UUID) -> DataRightsRequest:
        req = self.db.get(DataRightsRequest, request_id)
        if req is None:
            raise NotFoundError("NOT_FOUND", "data-rights request not found")
        return req

    def start(self, request_id: uuid.UUID, actor: User, correlation_id: str) -> DataRightsRequest:
        req = self._get(request_id)
        if req.status != "submitted":
            raise BadRequestError("BAD_REQUEST", "request is not submitted")
        req.status = "in_progress"
        self.audit.record(
            action="data_rights.start", entity_type="data_rights_request", entity_id=req.id,
            outcome="success", correlation_id=correlation_id, actor=actor,
        )
        self.db.commit()
        return req

    def export_data(self, customer_id: int) -> dict[str, Any]:
        user = self.db.get(User, customer_id)
        if user is None:
            raise NotFoundError("NOT_FOUND", "customer not found")
        orders = self.db.scalars(select(Order).where(Order.customer_id == customer_id)).all()
        return {
            "profile": {
                "id": user.id, "email": user.email, "display_name": user.display_name,
                "consent_marketing": user.consent_marketing, "consent_messages": user.consent_messages,
                "consent_recorded_at": user.consent_recorded_at.isoformat() if user.consent_recorded_at else None,
            },
            "orders": [
                {"id": str(o.id), "reference": o.reference, "status": o.status,
                 "total_minor": o.total_minor, "currency": o.currency}
                for o in orders
            ],
        }

    def complete(
        self, request_id: uuid.UUID, actor: User, correlation_id: str, corrections: dict[str, str] | None = None
    ) -> DataRightsRequest:
        req = self._get(request_id)
        if req.status not in ("submitted", "in_progress"):
            raise BadRequestError("BAD_REQUEST", "request already closed")
        customer = self.db.get(User, req.customer_id)
        if customer is None:
            raise NotFoundError("NOT_FOUND", "customer not found")
        if req.request_type == "deletion":
            self.anonymise_user(customer, actor, correlation_id)
        elif req.request_type == "correction" and corrections:
            if "display_name" in corrections:
                customer.display_name = corrections["display_name"]
        req.status = "completed"
        self.audit.record(
            action="data_rights.complete", entity_type="data_rights_request", entity_id=req.id,
            outcome="success", severity="security", correlation_id=correlation_id, actor=actor,
            details={"type": req.request_type},
        )
        self.db.commit()
        return req

    def reject(self, request_id: uuid.UUID, actor: User, correlation_id: str) -> DataRightsRequest:
        req = self._get(request_id)
        if req.status not in ("submitted", "in_progress"):
            raise BadRequestError("BAD_REQUEST", "request already closed")
        req.status = "rejected"
        self.audit.record(
            action="data_rights.reject", entity_type="data_rights_request", entity_id=req.id,
            outcome="success", correlation_id=correlation_id, actor=actor,
        )
        self.db.commit()
        return req

    def anonymise_user(self, user: User, actor: User | None, correlation_id: str) -> User:
        """Erase personal data in place; orders and audit rows keep their (now unlinkable) integer id."""
        user.email = f"anonymised-{user.id}@anonymised.invalid"
        user.display_name = "Anonymised customer"
        user.hashed_password = "!"  # not a bcrypt hash: can never verify
        user.is_active = False
        user.consent_marketing = False
        user.consent_messages = False
        user.anonymised_at = utcnow()
        AuthService(self.db).revoke_all(user.id)
        self.audit.record(
            action="user.anonymise", entity_type="user", entity_id=user.id, outcome="success",
            severity="security", correlation_id=correlation_id, actor=actor,
        )
        self.db.flush()
        return user
