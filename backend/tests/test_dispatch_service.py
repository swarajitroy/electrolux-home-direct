# ruff: noqa: E501
from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.stubs.asset_registration_stub import AssetRegistrationStub
from app.adapters.stubs.sandbox_psp import SandboxPspAdapter
from app.config import get_settings
from app.core.errors import AppError, ConflictError
from app.models.fulfilment import Asset
from app.models.platform import AuditLog, OutboxEvent, WorkItem
from app.schemas.dispatch import DispatchRequest
from app.services.dispatch_service import DispatchService
from tests.factories import make_order, make_order_line, make_payment, make_user


def _svc(db: Session) -> DispatchService:
    return DispatchService(db, AssetRegistrationStub(), SandboxPspAdapter())


def _order(db: Session, status: str = "job_sheet_issued"):  # type: ignore[no-untyped-def]
    order = make_order(db, status=status)
    line = make_order_line(db, order)
    return order, line


def test_scan_success(db_session: Session) -> None:
    order, line = _order(db_session)
    crew = make_user(db_session, role="crew")
    res = _svc(db_session).scan(order.id, DispatchRequest(serial_number="SAMPLE-SN-9001"), crew, "c1")
    assert res.order_status == "dispatched" and res.asset_registration_status == "registration_pending"
    assert line.serial_number == "SAMPLE-SN-9001"
    assert db_session.scalars(select(Asset)).one().registration_source == "d2c"
    assert db_session.scalars(select(WorkItem).where(WorkItem.work_type == "asset_registration")).one()
    assert db_session.scalars(select(OutboxEvent).where(OutboxEvent.event_type == "order.dispatched")).one()


def test_bad_format(db_session: Session) -> None:
    order, _ = _order(db_session)
    with pytest.raises(AppError):
        _svc(db_session).scan(order.id, DispatchRequest(serial_number="bogus"), make_user(db_session, role="crew"), "c")


def test_mismatch_other_line_no_state_change(db_session: Session) -> None:
    o1, l1 = _order(db_session)
    o2, l2 = _order(db_session)
    crew = make_user(db_session, role="crew")
    _svc(db_session).scan(o1.id, DispatchRequest(serial_number="SAMPLE-SN-9002"), crew, "c")
    with pytest.raises(ConflictError) as ei:
        _svc(db_session).scan(o2.id, DispatchRequest(serial_number="SAMPLE-SN-9002"), crew, "c")
    assert ei.value.code == "SERIAL_MISMATCH"
    assert l2.serial_number is None and o2.status == "job_sheet_issued"
    sec = db_session.scalars(select(AuditLog).where(AuditLog.severity == "security")).all()
    assert len(sec) == 1


def test_mismatch_known_serial_wrong_order(db_session: Session) -> None:
    order, _ = _order(db_session)
    with pytest.raises(ConflictError):
        _svc(db_session).scan(order.id, DispatchRequest(serial_number="SAMPLE-SN-4471"), make_user(db_session, role="crew"), "c")


def test_idempotent_repeat(db_session: Session) -> None:
    order, _ = _order(db_session)
    crew = make_user(db_session, role="crew")
    a = _svc(db_session).scan(order.id, DispatchRequest(serial_number="SAMPLE-SN-9003"), crew, "c")
    b = _svc(db_session).scan(order.id, DispatchRequest(serial_number="SAMPLE-SN-9003"), crew, "c")
    assert b.idempotent_replay and b.asset_id == a.asset_id
    assert len(db_session.scalars(select(Asset)).all()) == 1
    assert len(db_session.scalars(select(OutboxEvent).where(OutboxEvent.event_type == "order.dispatched")).all()) == 1


def test_capture_only_when_configured_for_dispatch(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    crew = make_user(db_session, role="crew")
    o1, _ = _order(db_session)
    make_payment(db_session, o1, status="authorized")
    assert _svc(db_session).scan(o1.id, DispatchRequest(serial_number="SAMPLE-SN-9004"), crew, "c").capture_requested is False
    monkeypatch.setenv("CAPTURE_EVENT", "dispatch")
    get_settings.cache_clear()
    try:
        o2, _ = _order(db_session)
        make_payment(db_session, o2, status="authorized")
        assert _svc(db_session).scan(o2.id, DispatchRequest(serial_number="SAMPLE-SN-9005"), crew, "c").capture_requested is True
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
