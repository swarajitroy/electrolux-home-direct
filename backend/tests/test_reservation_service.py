"""FR-007 ReservationService: guarded capacity decrement, partner failure, replay."""
from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters import PartnerTimeoutError
from app.adapters.stubs.tms_capacity_stub import TmsCapacityStub
from app.core.errors import ConflictError, PermissionDeniedError
from app.models.commerce import CapacityWindow, DeliveryBooking, Order
from app.models.platform import OutboxEvent
from app.schemas.order import OrderCreateRequest
from app.services.reservation_service import ReservationService
from tests.factories import make_user, make_window
from tests.test_order_service import prepare, service


def _order(db: Session, window: CapacityWindow | None = None):  # type: ignore[no-untyped-def]
    user, quote, pay = prepare(db, window=window)
    svc, _ = service(db)
    body = svc.create(OrderCreateRequest(checkout_quote_id=quote.id, payment_id=pay.id), user, f"o-{quote.id}", "c")[1]
    return user, db.get(Order, __import__("uuid").UUID(body["id"]))


def test_reserve_commits_and_emits(db_session: Session) -> None:
    window = make_window(db_session, remaining_capacity=2)
    user, order = _order(db_session, window)
    status, body = ReservationService(db_session, TmsCapacityStub()).reserve(order.id, user, "r1", "c")
    assert status == 201 and body["order_status"] == "capacity_reserved" and body["booking"]["status"] == "committed"
    assert db_session.get(CapacityWindow, window.id).remaining_capacity == 1  # type: ignore[union-attr]
    assert db_session.scalars(select(OutboxEvent).where(OutboxEvent.event_type == "capacity.reserved")).one()


def test_replay_does_not_double_decrement(db_session: Session) -> None:
    window = make_window(db_session, remaining_capacity=2)
    user, order = _order(db_session, window)
    svc = ReservationService(db_session, TmsCapacityStub())
    svc.reserve(order.id, user, "r1", "c")
    assert svc.reserve(order.id, user, "r1", "c")[0] == 201
    assert db_session.get(CapacityWindow, window.id).remaining_capacity == 1  # type: ignore[union-attr]
    with pytest.raises(ConflictError):  # different key, order no longer `created`
        svc.reserve(order.id, user, "r2", "c")


def test_last_slot_goes_to_one_order(db_session: Session) -> None:
    window = make_window(db_session, remaining_capacity=1)
    u1, o1 = _order(db_session, window)
    u2, o2 = _order(db_session, window)
    svc = ReservationService(db_session, TmsCapacityStub())
    svc.reserve(o1.id, u1, "r1", "c")
    with pytest.raises(ConflictError) as err:
        svc.reserve(o2.id, u2, "r2", "c")
    assert err.value.code == "CAPACITY_UNAVAILABLE"
    assert db_session.get(CapacityWindow, window.id).remaining_capacity == 0  # type: ignore[union-attr]
    booking = db_session.scalars(select(DeliveryBooking).where(DeliveryBooking.order_id == o2.id)).one()
    assert booking.status == "failed" and db_session.get(Order, o2.id).status == "created"  # type: ignore[union-attr]


@pytest.mark.parametrize("mode", ["timeout", "refuse"])
def test_partner_failure_leaves_order_created(db_session: Session, mode: str) -> None:
    user, order = _order(db_session)
    tms = TmsCapacityStub()
    if mode == "timeout":
        tms.commit_mode = "timeout"
    else:
        tms.refuse_commits = True
    with pytest.raises((PartnerTimeoutError, ConflictError)):
        ReservationService(db_session, tms).reserve(order.id, user, "r1", "c")
    assert db_session.scalars(select(DeliveryBooking).where(DeliveryBooking.order_id == order.id)).one().status == "failed"
    assert db_session.get(Order, order.id).status == "created"  # type: ignore[union-attr]
    assert db_session.scalars(select(OutboxEvent).where(OutboxEvent.event_type == "capacity.reserved")).first() is None


def test_ownership(db_session: Session) -> None:
    _, order = _order(db_session)
    with pytest.raises(PermissionDeniedError):
        ReservationService(db_session, TmsCapacityStub()).reserve(order.id, make_user(db_session), "r1", "c")
