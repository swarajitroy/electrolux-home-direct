"""Payment integration: the capture trigger, outbox event and worker handlers end to end."""
from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

import app.routers.payments as payments_router
from app.adapters.stubs.sandbox_psp import SandboxPspAdapter
from app.config import get_settings
from app.models.commerce import PaymentAttempt
from app.models.platform import OutboxEvent, WorkItem
from app.schemas.payment import PaymentAuthorizationRequest
from app.services.payment_service import PaymentCaptureTrigger, PaymentService
from app.workers.runner import run_once
from tests.factories import make_order, make_quote, make_user


def _setup(db: Session, token: str = "tok_test_approve"):  # type: ignore[no-untyped-def]
    user = make_user(db)
    quote = make_quote(db, customer=user)
    psp = SandboxPspAdapter()
    payments_router._psp = psp  # the worker handler resolves the module adapter
    svc = PaymentService(db, psp)
    res = svc.authorize(
        PaymentAuthorizationRequest(
            checkout_quote_id=quote.id, payment_token=token, amount_minor=quote.total_minor, currency=quote.currency
        ),
        user, "k1", "c1",
    )[1]
    order = make_order(db, user)
    svc.attach_order(res.id, order.id)
    db.commit()
    return psp, order, res.id


@pytest.fixture(autouse=True)
def _restore_psp():  # type: ignore[no-untyped-def]
    original = payments_router._psp
    yield
    payments_router._psp = original


def test_trigger_then_worker_captures(db_session: Session) -> None:
    psp, order, pid = _setup(db_session)
    assert PaymentCaptureTrigger(db_session, psp).request_capture_for_event(order.id, get_settings().CAPTURE_EVENT, "c9")
    db_session.commit()
    assert db_session.scalars(select(OutboxEvent).where(OutboxEvent.event_type == "payment.capture_requested")).one()
    for _ in range(3):  # outbox -> work item -> capture -> payment.captured event
        run_once(db_session)
    attempt = db_session.get(PaymentAttempt, pid)
    assert attempt is not None and attempt.status == "captured"
    assert db_session.scalars(select(WorkItem).where(WorkItem.work_type == "payment_capture")).one().status == "succeeded"
    assert order.payment_status == "captured"


def test_worker_records_capture_failure(db_session: Session) -> None:
    psp, order, pid = _setup(db_session, "tok_test_capture_fail")
    PaymentCaptureTrigger(db_session, psp).request_capture_for_event(order.id, get_settings().CAPTURE_EVENT)
    db_session.commit()
    for _ in range(3):
        run_once(db_session)
    attempt = db_session.get(PaymentAttempt, pid)
    assert attempt is not None and attempt.status == "capture_failed"


def test_non_approved_event_creates_no_work(db_session: Session) -> None:
    psp, order, _ = _setup(db_session)
    other = "dispatch" if get_settings().CAPTURE_EVENT == "delivery" else "delivery"
    assert PaymentCaptureTrigger(db_session, psp).request_capture_for_event(order.id, other) is False
    db_session.commit()
    run_once(db_session)
    assert db_session.scalars(select(WorkItem).where(WorkItem.work_type == "payment_capture")).first() is None
