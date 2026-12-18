"""PaymentService unit tests: authorise, reconcile, capture state machine, trigger gating."""
from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters import PartnerTimeoutError
from app.adapters.stubs.sandbox_psp import SandboxPspAdapter
from app.config import get_settings
from app.core.errors import AppError, ConflictError
from app.models.commerce import PaymentAttempt
from app.schemas.payment import PaymentAuthorizationRequest
from app.services.payment_service import PaymentCaptureTrigger, PaymentService
from tests.factories import make_order, make_quote, make_user


def _body(quote, token: str = "tok_test_approve", **kw):  # type: ignore[no-untyped-def]
    data = dict(checkout_quote_id=quote.id, payment_token=token, amount_minor=quote.total_minor, currency=quote.currency)
    data.update(kw)
    return PaymentAuthorizationRequest(**data)


def test_authorize_stores_authorized_attempt(db_session: Session) -> None:
    user = make_user(db_session)
    quote = make_quote(db_session, customer=user)
    status, res = PaymentService(db_session, SandboxPspAdapter()).authorize(_body(quote), user, "k1", "c1")
    assert status == 201 and res.status == "authorized"
    assert db_session.scalars(select(PaymentAttempt)).one().amount_minor == quote.total_minor


def test_replay_returns_same_payment_without_second_provider_call(db_session: Session) -> None:
    user = make_user(db_session)
    quote = make_quote(db_session, customer=user)
    psp = SandboxPspAdapter()
    svc = PaymentService(db_session, psp)
    first = svc.authorize(_body(quote), user, "k1", "c1")[1]
    second = svc.authorize(_body(quote), user, "k1", "c2")[1]
    assert first.id == second.id and psp.authorize_calls == 1


def test_key_reuse_with_different_body_conflicts(db_session: Session) -> None:
    user = make_user(db_session)
    quote = make_quote(db_session, customer=user)
    svc = PaymentService(db_session, SandboxPspAdapter())
    svc.authorize(_body(quote), user, "k1", "c1")
    with pytest.raises(ConflictError) as exc:
        svc.authorize(_body(quote, token="tok_test_decline"), user, "k1", "c1")
    assert exc.value.code == "IDEMPOTENCY_KEY_REUSED"


def test_declined_is_stored_and_raises(db_session: Session) -> None:
    user = make_user(db_session)
    quote = make_quote(db_session, customer=user)
    with pytest.raises(ConflictError) as exc:
        PaymentService(db_session, SandboxPspAdapter()).authorize(_body(quote, "tok_test_decline"), user, "k1", "c1")
    assert exc.value.code == "PAYMENT_AUTHORIZATION_FAILED"
    assert db_session.scalars(select(PaymentAttempt)).one().status == "authorization_failed"


def test_timeout_then_retry_reconciles_through_get_status(db_session: Session) -> None:
    user = make_user(db_session)
    quote = make_quote(db_session, customer=user)
    psp = SandboxPspAdapter()
    svc = PaymentService(db_session, psp)
    with pytest.raises(PartnerTimeoutError):
        svc.authorize(_body(quote, "tok_test_ambiguous"), user, "k1", "c1")
    assert db_session.scalars(select(PaymentAttempt)).first() is None  # never a confirmation
    _, res = svc.authorize(_body(quote, "tok_test_ambiguous"), user, "k1", "c2")
    assert res.status == "authorized" and psp.authorize_calls == 1


def test_pure_timeout_never_confirms(db_session: Session) -> None:
    user = make_user(db_session)
    quote = make_quote(db_session, customer=user)
    with pytest.raises(PartnerTimeoutError):
        PaymentService(db_session, SandboxPspAdapter()).authorize(_body(quote, "tok_test_timeout"), user, "k1", "c1")
    assert db_session.scalars(select(PaymentAttempt)).first() is None


def test_amount_or_currency_mismatch_rejected(db_session: Session) -> None:
    user = make_user(db_session)
    quote = make_quote(db_session, customer=user)
    svc = PaymentService(db_session, SandboxPspAdapter())
    with pytest.raises(AppError) as exc:
        svc.authorize(_body(quote, amount_minor=quote.total_minor - 1), user, "k1", "c1")
    assert exc.value.status_code == 422
    with pytest.raises(AppError):
        svc.authorize(_body(quote, currency="USD"), user, "k2", "c1")


def test_missing_key_and_foreign_quote(db_session: Session) -> None:
    user, other = make_user(db_session), make_user(db_session)
    quote = make_quote(db_session, customer=other)
    svc = PaymentService(db_session, SandboxPspAdapter())
    with pytest.raises(AppError) as exc:
        svc.authorize(_body(quote), user, " ", "c1")
    assert exc.value.status_code == 400
    with pytest.raises(AppError) as exc2:
        svc.authorize(_body(quote), user, "k1", "c1")
    assert exc2.value.status_code == 404


def _authorized(db: Session, token: str = "tok_test_approve"):  # type: ignore[no-untyped-def]
    user = make_user(db)
    quote = make_quote(db, customer=user)
    psp = SandboxPspAdapter()
    svc = PaymentService(db, psp)
    res = svc.authorize(_body(quote, token), user, "k1", "c1")[1]
    order = make_order(db, user, payment_status="authorized")
    attempt = svc.attach_order(res.id, order.id)
    return svc, attempt, order, psp


def test_capture_is_idempotent(db_session: Session) -> None:
    svc, attempt, order, psp = _authorized(db_session)
    assert svc.capture(attempt.id, "c").status == "captured"
    assert svc.capture(attempt.id, "c").status == "captured"
    assert psp.capture_calls == 1 and order.payment_status == "captured"


def test_capture_failure_state(db_session: Session) -> None:
    svc, attempt, order, _ = _authorized(db_session, "tok_test_capture_fail")
    assert svc.capture(attempt.id, "c").status == "capture_failed"
    assert order.payment_status == "capture_failed"


def test_capture_event_must_match_approved_event(db_session: Session) -> None:
    svc, attempt, _, _ = _authorized(db_session)
    other = "dispatch" if get_settings().CAPTURE_EVENT == "delivery" else "delivery"
    with pytest.raises(ConflictError):
        svc.capture(attempt.id, "c", event=other)
    assert attempt.status == "authorized"


def test_trigger_only_queues_for_approved_event(db_session: Session) -> None:
    svc, attempt, order, psp = _authorized(db_session)
    trigger = PaymentCaptureTrigger(db_session, psp)
    approved = get_settings().CAPTURE_EVENT
    other = "dispatch" if approved == "delivery" else "delivery"
    assert trigger.request_capture_for_event(order.id, other) is False
    assert attempt.status == "authorized"
    assert trigger.request_capture_for_event(order.id, approved) is True
    assert attempt.status == "capture_pending" and attempt.capture_event == approved
    assert trigger.request_capture_for_event(order.id, approved) is False  # no duplicate request
