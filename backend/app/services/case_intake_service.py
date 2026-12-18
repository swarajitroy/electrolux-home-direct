"""FR-015 damage report intake: owned order line, reason damaged, evidence references, audit + outbox."""
from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.adapters import call_with_retry
from app.adapters.evidence_storage import EvidenceStorageAdapter
from app.adapters.pim import PimAdapter
from app.config import get_settings
from app.core.errors import BadRequestError, NotFoundError, PermissionDeniedError
from app.models.commerce import Order
from app.models.fulfilment import CaseEvidence, PostPurchaseCase
from app.models.user import User
from app.repositories.case_repository import CaseRepository
from app.schemas.damage_case import DamageCaseRequest, DamageCaseResponse
from app.services.audit_service import AuditService
from app.services.idempotency_service import IdempotencyService
from app.services.outbox_service import OutboxService

ENDPOINT = "POST /damage-cases"
CARE_ROLES = ("care", "admin")


class CaseIntakeService:
    def __init__(self, db: Session, storage: EvidenceStorageAdapter, pim: PimAdapter) -> None:
        self.db = db
        self.storage = storage
        self.pim = pim
        self.repo = CaseRepository(db)

    # ----- helpers -------------------------------------------------------
    def _item_name(self, sku: str, correlation_id: str) -> str:
        try:
            products = call_with_retry(lambda: self.pim.list_products(get_settings().MARKET, correlation_id))
        except Exception:  # display name only; never fail a read because the catalogue is down
            return sku
        return next((p.name for p in products if p.sku == sku), sku)

    def _response(self, case: PostPurchaseCase, correlation_id: str) -> DamageCaseResponse:
        found = self.repo.line_with_order(case.order_line_id)
        assert found is not None
        line, order = found
        return DamageCaseResponse(
            id=case.id, reference=case.reference, order_line_id=line.id, order_reference=order.reference,
            item_name=self._item_name(line.sku, correlation_id), case_type=case.case_type, reason=case.reason,
            status=case.status, channel=case.channel, photo_count=len(self.repo.evidence(case.id)),
            created_at=case.created_at,
        )

    def _authorise(self, user: User, order: Order) -> None:
        if user.role in CARE_ROLES:
            return
        if user.role != "customer" or order.customer_id != user.id:
            raise PermissionDeniedError("FORBIDDEN", "Order line belongs to another customer")

    # ----- commands ------------------------------------------------------
    def submit(
        self, req: DamageCaseRequest, user: User, idempotency_key: str, correlation_id: str
    ) -> tuple[int, DamageCaseResponse]:
        if not idempotency_key or len(idempotency_key) > 128:
            raise BadRequestError("BAD_REQUEST", "Idempotency-Key header is required")
        payload = req.model_dump(mode="json")
        idem = IdempotencyService(self.db)
        replay = idem.lookup(str(user.id), ENDPOINT, idempotency_key, payload)
        if replay is not None:
            return replay[0], DamageCaseResponse.model_validate(replay[1])

        found = self.repo.line_with_order(req.order_line_id)
        if found is None:
            raise NotFoundError("NOT_FOUND", "Order line not found")
        line, order = found
        self._authorise(user, order)
        on_behalf = user.role in CARE_ROLES
        if req.customer_id is not None and req.customer_id != order.customer_id:
            raise BadRequestError("BAD_REQUEST", "Customer does not own this order line")

        refs = list(dict.fromkeys(req.photo_references))
        if not on_behalf and not refs:
            raise BadRequestError("BAD_REQUEST", "At least one photo is required")
        evidence: list[CaseEvidence] = []
        for ref in refs:
            obj = self.storage.head(ref)
            if obj is None:
                raise BadRequestError("BAD_REQUEST", "Unknown photo reference")
            if not on_behalf and obj.owner_id != user.id:
                raise PermissionDeniedError("FORBIDDEN", "Photo was not uploaded by this customer")
            evidence.append(CaseEvidence(object_reference=ref, media_type=obj.media_type))

        case = PostPurchaseCase(
            reference=f"HD-CASE-{uuid.uuid4().hex[:8].upper()}", order_line_id=line.id, case_type="damage",
            reason="damaged", status="submitted", channel="care" if on_behalf else "web",
        )
        self.repo.add(case, evidence)
        AuditService(self.db).record(
            action="damage_case.submitted", entity_type="post_purchase_case", entity_id=case.id, outcome="success",
            correlation_id=correlation_id, actor=user,
            details={"reference": case.reference, "channel": case.channel, "photo_count": len(evidence)},
        )
        OutboxService(self.db).publish(
            aggregate_type="post_purchase_case", aggregate_id=case.id, event_type="damage_case.submitted",
            payload={"case_id": str(case.id), "reference": case.reference, "order_line_id": str(line.id),
                     "channel": case.channel},
            correlation_id=correlation_id,
        )
        response = self._response(case, correlation_id)
        idem.store(str(user.id), ENDPOINT, idempotency_key, payload, 201, response.model_dump(mode="json"))
        return 201, response

    def get(self, case_id: uuid.UUID, user: User, correlation_id: str) -> DamageCaseResponse:
        case = self.repo.get(case_id)
        if case is None:
            raise NotFoundError("NOT_FOUND", "Case not found")
        found = self.repo.line_with_order(case.order_line_id)
        assert found is not None
        self._authorise(user, found[1])
        AuditService(self.db).record(
            action="damage_case.viewed", entity_type="post_purchase_case", entity_id=case.id,
            outcome="success", correlation_id=correlation_id, actor=user,
        )
        return self._response(case, correlation_id)
