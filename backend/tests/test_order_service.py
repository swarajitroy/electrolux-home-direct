"""FR-006 OrderCompositionService: replay, validation, atomic create, compensation."""
from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.stubs.pim_stub import PimStub
from app.adapters.stubs.sandbox_psp import SandboxPspAdapter
from app.adapters.stubs.tms_capacity_stub import TmsCapacityStub
from app.core.errors import AppError, ConflictError, NotFoundError
from app.core.timeutil import utcnow
from app.models.commerce import CapacityHold, CheckoutQuote, DeliveryBooking, Order, OrderLine, PaymentAttempt
from app.models.platform import AuditLog, OutboxEvent
from app.models.user import User
from app.schemas.order import OrderCreateRequest
from app.schemas.payment import PaymentAuthorizationRequest
from app.services.order_service import OrderCompositionService
from app.services.payment_service import PaymentService
from tests.factories import make_fit_check, make_hold, make_quote, make_user, make_window


def prepare(db: Session, user: User | None = None, window=None, **quote_kw):  # type: ignore[no-untyped-def]
    """quote + live hold + authorized payment for one customer."""
    user = user or make_user(db)
    quote = make_quote(db, customer=user, window=window, **quote_kw)
    make_hold(db, quote=quote)
    res = PaymentService(db, SandboxPspAdapter()).authorize(
        PaymentAuthorizationRequest(
            checkout_quote_id=quote.id, payment_token="tok_test_approve", amount_minor=quote.total_minor,
            currency=quote.currency,
        ),
        user, f"pay-{quote.id}", "c1",
    )[1]
    db.commit()
    return user, quote, res


def service(db: Session) -> tuple[OrderCompositionService, TmsCapacityStub]:
    tms = TmsCapacityStub()
    return OrderCompositionService(db, PimStub(), tms), tms


def test_create_order_atomic(db_session: Session) -> None:
    user, quote, pay = prepare(db_session)
    fit = make_fit_check(db_session, customer=user, sku=quote.sku)
    quote.services_json = {**quote.services_json, "fit_check_id": str(fit.id)}
    db_session.commit()
    svc, _ = service(db_session)
    status, body = svc.create(OrderCreateRequest(checkout_quote_id=quote.id, payment_id=pay.id), user, "k1", "corr")
    assert status == 201 and body["reference"].startswith("HD-")
    assert body["status"] == "created" and body["payment_status"] == "authorized"
    order = db_session.scalars(select(Order)).one()
    line = db_session.scalars(select(OrderLine).where(OrderLine.order_id == order.id)).one()
    assert fit.order_line_id == line.id
    assert db_session.get(PaymentAttempt, pay.id).order_id == order.id  # type: ignore[union-attr]
    assert db_session.get(CheckoutQuote, quote.id).status == "consumed"  # type: ignore[union-attr]
    assert db_session.scalars(select(DeliveryBooking)).one().status == "held"
    assert db_session.scalars(select(OutboxEvent).where(OutboxEvent.event_type == "order.created")).one()
    assert db_session.scalars(select(AuditLog).where(AuditLog.action == "order.created")).one()


def test_replay_and_key_reuse(db_session: Session) -> None:
    user, quote, pay = prepare(db_session)
    svc, _ = service(db_session)
    req = OrderCreateRequest(checkout_quote_id=quote.id, payment_id=pay.id)
    first = svc.create(req, user, "k1", "c")[1]
    again = svc.create(req, user, "k1", "c")[1]
    assert again["id"] == first["id"]
    assert len(list(db_session.scalars(select(Order)))) == 1
    other_user, other_quote, other_pay = prepare(db_session, user=user)
    with pytest.raises(ConflictError) as err:
        svc.create(OrderCreateRequest(checkout_quote_id=other_quote.id, payment_id=other_pay.id), user, "k1", "c")
    assert err.value.code == "IDEMPOTENCY_KEY_REUSED"


def test_reused_hold_conflicts(db_session: Session) -> None:
    user, quote, pay = prepare(db_session)
    svc, _ = service(db_session)
    req = OrderCreateRequest(checkout_quote_id=quote.id, payment_id=pay.id)
    svc.create(req, user, "k1", "c")
    with pytest.raises(ConflictError) as err:
        svc.create(req, user, "k2", "c")
    assert err.value.code == "CONFLICT"


def test_expired_or_foreign_quote_and_dead_hold(db_session: Session) -> None:
    user, quote, pay = prepare(db_session)
    svc, _ = service(db_session)
    stranger = make_user(db_session)
    with pytest.raises(NotFoundError):
        svc.create(OrderCreateRequest(checkout_quote_id=quote.id, payment_id=pay.id), stranger, "k1", "c")
    quote.expires_at = utcnow() - timedelta(minutes=1)
    db_session.commit()
    with pytest.raises(ConflictError):
        svc.create(OrderCreateRequest(checkout_quote_id=quote.id, payment_id=pay.id), user, "k2", "c")
    user2, quote2, pay2 = prepare(db_session)
    hold = db_session.scalars(select(CapacityHold).where(CapacityHold.checkout_quote_id == quote2.id)).one()
    hold.status = "released"
    db_session.commit()
    with pytest.raises(ConflictError) as err:
        svc.create(OrderCreateRequest(checkout_quote_id=quote2.id, payment_id=pay2.id), user2, "k3", "c")
    assert err.value.code == "CAPACITY_UNAVAILABLE"


def test_amount_must_match_quote(db_session: Session) -> None:
    user, quote, pay = prepare(db_session)
    quote.total_minor += 1
    db_session.commit()
    svc, _ = service(db_session)
    with pytest.raises(AppError) as err:
        svc.create(OrderCreateRequest(checkout_quote_id=quote.id, payment_id=pay.id), user, "k1", "c")
    assert err.value.code == "VALIDATION_ERROR"


def test_commit_failure_releases_hold_and_flags(db_session: Session) -> None:
    user, quote, pay = prepare(db_session)
    svc, tms = service(db_session)
    hold = db_session.scalars(select(CapacityHold)).one()
    tms.holds[hold.partner_reference] = str(hold.window_id)

    AuditLogRecorder.install(svc)
    with pytest.raises(AppError):
        svc.create(OrderCreateRequest(checkout_quote_id=quote.id, payment_id=pay.id), user, "k1", "c")
    assert hold.partner_reference in tms.released
    assert db_session.scalars(select(Order)).first() is None
    flagged = db_session.scalars(select(AuditLog).where(AuditLog.action == "order.create_failed")).one()
    assert flagged.details_json["reconciliation_required"] is True


class AuditLogRecorder:
    """Lets the first audit call fail (the order write) and later calls (the compensation record) succeed."""

    @staticmethod
    def install(svc: OrderCompositionService):  # type: ignore[no-untyped-def]
        from app.services.audit_service import AuditService

        real = AuditService(svc.db).record
        state = {"first": True}

        def flaky(**kw):  # type: ignore[no-untyped-def]
            if state["first"]:
                state["first"] = False
                raise RuntimeError("db down")
            return real(**kw)

        svc.audit.record = flaky  # type: ignore[method-assign]
        return lambda: None


def test_ownership_on_reads(db_session: Session) -> None:
    from app.core.errors import PermissionDeniedError

    user, quote, pay = prepare(db_session)
    svc, _ = service(db_session)
    body = svc.create(OrderCreateRequest(checkout_quote_id=quote.id, payment_id=pay.id), user, "k1", "c")[1]
    order = db_session.scalars(select(Order)).one()
    assert svc.get(order.id, user).reference == body["reference"]
    with pytest.raises(PermissionDeniedError):
        svc.get(order.id, make_user(db_session))
    care = make_user(db_session, role="care")
    assert svc.list_orders(care, 50, 0).total == 1
    assert svc.list_orders(make_user(db_session), 50, 0).total == 0
    _ = make_window
