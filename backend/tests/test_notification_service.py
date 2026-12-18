# ruff: noqa: E501
from __future__ import annotations

import re

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.messaging import MessagingTerminalError, MessagingTransientError
from app.adapters.stubs.consent_stub import DbConsentStub
from app.adapters.stubs.messaging_stub import MessagingStub
from app.core.timeutil import utcnow
from app.models.commerce import NotificationDelivery, Order
from app.models.platform import WorkItem
from app.models.user import User
from app.services.notification_service import NotificationService, backoff_seconds, render_body
from tests.factories import make_order, make_user, make_window


def _item(db: Session, order: Order, kind: str = "reminder", **kw: object) -> WorkItem:
    item = NotificationService.enqueue(db, order.id, kind, "corr-1")
    for k, v in kw.items():
        setattr(item, k, v)
    db.commit()
    return item


def _svc(db: Session, stub: MessagingStub | None = None) -> tuple[NotificationService, MessagingStub]:
    m = stub or MessagingStub()
    return NotificationService(db, DbConsentStub(db), m), m


def _consenting(db: Session) -> User:
    u = make_user(db)
    u.consent_messages = True
    u.consent_recorded_at = utcnow()
    return u


def test_sent_when_consent_granted(seeded: Session) -> None:
    order = make_order(seeded, _consenting(seeded))
    item = _item(seeded, order)
    svc, stub = _svc(seeded)
    d = svc.deliver(item)
    assert d is not None and d.status == "sent" and d.consent_decision == "granted" and d.attempt_count == 1
    assert d.provider_reference and d.kind == "reminder" and len(stub.sent) == 1
    assert d.correlation_id == "corr-1"


def test_withdrawn_consent_suppressed_without_send(seeded: Session) -> None:
    user = _consenting(seeded)
    user.consent_messages = False
    order = make_order(seeded, user)
    item = _item(seeded, order)
    svc, stub = _svc(seeded)
    d = svc.deliver(item)
    assert d is not None and d.status == "suppressed" and d.consent_decision == "withdrawn" and stub.sent == []


def test_no_consent_record_suppressed(seeded: Session) -> None:
    order = make_order(seeded, make_user(seeded))
    d = _svc(seeded)[0].deliver(_item(seeded, order))
    assert d is not None and d.status == "suppressed" and d.consent_decision == "not_found"


def test_transient_failure_is_retryable_then_dead_letters(seeded: Session) -> None:
    user = _consenting(seeded)
    order = make_order(seeded, user, reference="HD-X-MSGTRANSIENT")
    item = _item(seeded, order, attempt_count=1)
    svc, _ = _svc(seeded)
    with pytest.raises(MessagingTransientError):
        svc.deliver(item)
    d = seeded.scalars(select(NotificationDelivery).where(NotificationDelivery.order_id == order.id)).one()
    assert d.status == "retryable_failure" and d.attempt_count == 1 and d.error_code == "PROVIDER_TRANSIENT"
    item.attempt_count = 5
    with pytest.raises(MessagingTransientError):
        svc.deliver(item)
    seeded.refresh(d)
    assert d.status == "failed" and d.attempt_count == 2
    assert backoff_seconds(1) < backoff_seconds(2) < backoff_seconds(3)


def test_terminal_failure_marked_failed_without_retry(seeded: Session) -> None:
    order = make_order(seeded, _consenting(seeded), reference="HD-X-MSGTERMINAL")
    d = _svc(seeded)[0].deliver(_item(seeded, order))
    assert d is not None and d.status == "failed" and d.error_code == "PROVIDER_REJECTED"
    assert issubclass(MessagingTerminalError, Exception)


def test_redelivered_item_does_not_send_twice(seeded: Session) -> None:
    order = make_order(seeded, _consenting(seeded))
    item = _item(seeded, order)
    svc, stub = _svc(seeded)
    svc.deliver(item)
    svc.deliver(item)
    assert len(stub.sent) == 1


@pytest.mark.parametrize("kind", ["reminder", "eta", "delayed", "delivered"])
def test_templates_contain_reference_and_no_crew_pii(seeded: Session, kind: str) -> None:
    win = make_window(seeded)
    body = render_body(kind, "HD-REF-1", win.starts_at, win.ends_at)
    assert "HD-REF-1" in body
    crew = seeded.scalars(select(User).where(User.role == "crew")).one()
    assert crew.display_name.split()[0] not in body and "crew" not in body.lower()
    assert "+" not in body
    assert not re.search(r"\+?\d[\d\s-]{8,}\d", body)
