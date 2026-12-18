from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.stubs.evidence_storage_stub import LocalEvidenceStorage
from app.adapters.stubs.pim_stub import PimStub
from app.core.errors import AppError
from app.models.platform import AuditLog, OutboxEvent
from app.models.user import User
from app.schemas.damage_case import DamageCaseRequest
from app.services.case_intake_service import CaseIntakeService
from tests.factories import make_order, make_order_line, make_user


def _svc(db: Session, tmp_path: Path) -> tuple[CaseIntakeService, LocalEvidenceStorage]:
    store = LocalEvidenceStorage(tmp_path)
    return CaseIntakeService(db, store, PimStub()), store


def test_submit_writes_case_audit_outbox(db_session: Session, tmp_path: Path) -> None:
    svc, store = _svc(db_session, tmp_path)
    cust = make_user(db_session)
    line = make_order_line(db_session, make_order(db_session, cust))
    ref = store.put(b"x", "image/jpeg", cust.id, "h").reference
    status, res = svc.submit(DamageCaseRequest(order_line_id=line.id, photo_references=[ref]), cust, "k1", "corr")
    assert status == 201 and res.reference.startswith("HD-CASE-") and res.photo_count == 1 and res.channel == "web"
    assert db_session.scalar(select(AuditLog).where(AuditLog.action == "damage_case.submitted"))
    assert db_session.scalar(select(OutboxEvent).where(OutboxEvent.event_type == "damage_case.submitted"))


def test_web_requires_photo_and_ownership(db_session: Session, tmp_path: Path) -> None:
    svc, store = _svc(db_session, tmp_path)
    cust = make_user(db_session)
    other = make_user(db_session)
    line = make_order_line(db_session, make_order(db_session, cust))
    with pytest.raises(AppError) as e:
        svc.submit(DamageCaseRequest(order_line_id=line.id), cust, "k", "c")
    assert e.value.status_code == 400
    ref = store.put(b"x", "image/jpeg", other.id, "h").reference
    with pytest.raises(AppError) as e2:
        svc.submit(DamageCaseRequest(order_line_id=line.id, photo_references=[ref]), other, "k", "c")
    assert e2.value.status_code == 403


def test_care_on_behalf_without_photos(db_session: Session, tmp_path: Path) -> None:
    svc, _ = _svc(db_session, tmp_path)
    cust = make_user(db_session)
    care = make_user(db_session, role="care")
    line = make_order_line(db_session, make_order(db_session, cust))
    _, res = svc.submit(DamageCaseRequest(order_line_id=line.id, customer_id=cust.id), care, "k", "c")
    assert res.channel == "care" and res.photo_count == 0
    assert isinstance(care, User)
