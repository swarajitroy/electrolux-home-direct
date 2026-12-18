# ruff: noqa: E501
from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.timeutil import utcnow
from app.models.commerce import NotificationDelivery
from app.models.fulfilment import FulfilmentEvidence
from app.models.platform import OutboxEvent, WorkItem
from app.services.completion_service import CompletionService
from app.workers.runner import run_once
from tests.factories import make_order, make_order_line, make_user


def _delivered(db: Session, collection: str):
    user = make_user(db)
    user.consent_messages = True
    user.consent_recorded_at = utcnow()
    order = make_order(db, user, status="delivered")
    make_order_line(db, order)
    db.add(FulfilmentEvidence(order_id=order.id, photo_references_json={"references": ["a"]}, signature_reference="s",
                              collection_status=collection, occurred_at=utcnow()))
    db.flush()
    return order


@pytest.mark.parametrize("collection,phrase", [
    ("collected", "was collected"), ("declined", "was declined"), ("exceptioned", "could not be completed"), ("not_requested", "was not requested"),
])
def test_event_chain_and_delivered_copy(seeded: Session, collection: str, phrase: str) -> None:
    order = _delivered(seeded, collection)
    OutboxEvent_ = OutboxEvent(aggregate_type="orders", aggregate_id=str(order.id), event_type="delivery.evidence_recorded", schema_version="1",
                               payload_json={"order_id": str(order.id)}, correlation_id="chain", status="ready", occurred_at=utcnow())
    seeded.add(OutboxEvent_)
    seeded.commit()
    run_once(seeded)
    run_once(seeded)
    delivered = seeded.scalars(select(OutboxEvent).where(OutboxEvent.event_type == "order.delivered")).one()
    assert delivered.payload_json["collection_status"] == collection and delivered.payload_json["order_reference"] == order.reference
    d = seeded.scalars(select(NotificationDelivery).where(NotificationDelivery.order_id == order.id, NotificationDelivery.kind == "delivered")).one()
    assert d.status == "sent" and phrase in (d.body or "")
    assert "Welcome to My Appliances" in (d.body or "") and "was delivered" in (d.body or "")
    low = (d.body or "").lower()
    assert "certificate" not in low and "driver" not in low and "crew" not in low


def test_complete_is_idempotent(seeded: Session) -> None:
    order = _delivered(seeded, "collected")
    assert CompletionService(seeded).complete(order.id, "c") is not None
    assert CompletionService(seeded).complete(order.id, "c") is None
    seeded.commit()
    items = [w for w in seeded.scalars(select(WorkItem).where(WorkItem.work_type == "notification_delivery")) if w.payload_json["kind"] == "delivered"]
    assert len(items) == 1


def test_unknown_order_is_ignored(seeded: Session) -> None:
    import uuid

    assert CompletionService(seeded).complete(uuid.uuid4(), "c") is None
