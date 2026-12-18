# ruff: noqa: E501
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.timeutil import utcnow
from app.models.commerce import NotificationDelivery, Order
from app.models.platform import OutboxEvent, WorkItem
from app.services.outbox_service import OutboxService
from app.workers import registry
from app.workers.runner import run_once
from tests.factories import make_order, make_user


def test_events_enqueue_and_runner_delivers(seeded: Session) -> None:
    user = make_user(seeded)
    user.consent_messages = True
    user.consent_recorded_at = utcnow()
    order = make_order(seeded, user)
    OutboxService(seeded).publish(aggregate_type="orders", aggregate_id=order.id, event_type="order.dispatched",
                                  payload={"order_id": str(order.id)}, correlation_id="c-eta")
    seeded.commit()
    # first pass dispatches the event (enqueues work), second pass delivers it
    run_once(seeded)
    run_once(seeded)
    d = seeded.scalars(select(NotificationDelivery).where(NotificationDelivery.order_id == order.id)).one()
    assert d.kind == "eta" and d.status == "sent" and order.reference in (d.body or "")


def test_each_event_maps_to_a_kind(seeded: Session) -> None:
    order = make_order(seeded, make_user(seeded))
    seeded.commit()
    for event, kind in (("capacity.reserved", "reminder"), ("delivery.delayed", "delayed"), ("delivery.evidence_recorded", "delivered")):
        ev = OutboxEvent(aggregate_type="orders", aggregate_id=str(order.id), event_type=event, schema_version="1",
                         payload_json={"order_id": str(order.id)}, correlation_id="c", status="ready", occurred_at=utcnow())
        for h in registry.event_handlers(event):
            h(seeded, ev)
        seeded.commit()
        kinds = [w.payload_json["kind"] for w in seeded.scalars(select(WorkItem).where(WorkItem.work_type == "notification_delivery"))]
        assert kind in kinds


def test_seed_rows_and_idempotent(seeded: Session) -> None:
    from app.seeds import notifications

    for ref in ("HD-SAMPLE-0001", "HD-SAMPLE-0002"):
        order = seeded.scalars(select(Order).where(Order.reference == ref)).one()
        rows = seeded.scalars(select(NotificationDelivery).where(NotificationDelivery.order_id == order.id)).all()
        assert {r.kind for r in rows} == {"reminder", "eta"} and all(ref in (r.body or "") for r in rows)
    before = len(seeded.scalars(select(NotificationDelivery)).all())
    notifications.seed(seeded)
    assert len(seeded.scalars(select(NotificationDelivery)).all()) == before
