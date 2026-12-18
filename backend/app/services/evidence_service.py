"""Evidence upload and short-lived signed access. Objects are private; bytes never enter the database."""
from __future__ import annotations

import hashlib
import hmac
from datetime import timedelta

from sqlalchemy.orm import Session

from app.adapters.evidence_storage import EvidenceStorageAdapter, StoredObject
from app.config import get_settings
from app.core.errors import AuthenticationError, BadRequestError, NotFoundError, PermissionDeniedError
from app.core.timeutil import utcnow
from app.models.user import User
from app.repositories.case_repository import CaseRepository
from app.schemas.evidence import EvidenceUploadResponse, EvidenceUrlResponse
from app.services.audit_service import AuditService

CARE_ROLES = ("care", "admin")


def _sign(reference: str, expires: int) -> str:
    key = get_settings().EVIDENCE_SIGNING_KEY.encode()
    return hmac.new(key, f"{reference}:{expires}".encode(), hashlib.sha256).hexdigest()


class EvidenceService:
    def __init__(self, db: Session, storage: EvidenceStorageAdapter) -> None:
        self.db = db
        self.storage = storage
        self.cases = CaseRepository(db)

    def upload(self, data: bytes, media_type: str, user: User, correlation_id: str) -> EvidenceUploadResponse:
        settings = get_settings()
        media = (media_type or "").split(";")[0].strip().lower()
        if media not in settings.evidence_allowed_types:
            raise BadRequestError("BAD_REQUEST", "Unsupported file type")
        if not data:
            raise BadRequestError("BAD_REQUEST", "Empty file")
        if len(data) > settings.EVIDENCE_MAX_BYTES:
            raise BadRequestError("BAD_REQUEST", "File is too large")
        digest = hashlib.sha256(data).hexdigest()
        obj = self.storage.put(data, media, user.id, digest)
        AuditService(self.db).record(
            action="evidence.uploaded", entity_type="evidence", entity_id=obj.reference, outcome="success",
            correlation_id=correlation_id, actor=user, details={"size_bytes": obj.size_bytes, "media_type": media},
        )
        return EvidenceUploadResponse(reference=obj.reference, media_type=media, size_bytes=obj.size_bytes, sha256=digest)

    def _may_access(self, obj: StoredObject, user: User) -> bool:
        if user.role in CARE_ROLES or obj.owner_id == user.id:
            return True
        from app.models.commerce import Order, OrderLine

        for ev in self.cases.evidence_by_reference(obj.reference):
            case = self.cases.get(ev.case_id)
            line = self.db.get(OrderLine, case.order_line_id) if case else None
            order = self.db.get(Order, line.order_id) if line else None
            if order is not None and order.customer_id == user.id:
                return True
        return False

    def signed_url(self, reference: str, user: User, base_path: str, correlation_id: str) -> EvidenceUrlResponse:
        obj = self.storage.head(reference)
        if obj is None:
            raise NotFoundError("NOT_FOUND", "Evidence not found")
        if not self._may_access(obj, user):
            raise PermissionDeniedError("FORBIDDEN", "Not allowed to view this evidence")
        expires_at = utcnow() + timedelta(seconds=get_settings().EVIDENCE_URL_TTL_SECONDS)
        expires = int(expires_at.timestamp())
        AuditService(self.db).record(
            action="evidence.url_issued", entity_type="evidence", entity_id=reference, outcome="success",
            correlation_id=correlation_id, actor=user,
        )
        return EvidenceUrlResponse(
            reference=reference, url=f"{base_path}/{reference}/content?expires={expires}&signature={_sign(reference, expires)}",
            expires_at=expires_at,
        )

    def read_signed(self, reference: str, expires: int, signature: str) -> tuple[bytes, str]:
        if not hmac.compare_digest(signature, _sign(reference, expires)):
            raise AuthenticationError("UNAUTHENTICATED", "Invalid evidence link")
        if expires < int(utcnow().timestamp()):
            raise AuthenticationError("UNAUTHENTICATED", "Evidence link expired")
        obj = self.storage.head(reference)
        data = self.storage.read(reference)
        if obj is None or data is None:
            raise NotFoundError("NOT_FOUND", "Evidence not found")
        return data, obj.media_type
