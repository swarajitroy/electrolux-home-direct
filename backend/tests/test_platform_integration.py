import sqlite3
import subprocess
import sys
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.timeutil import utcnow
from app.models.commerce import CapacityWindow, Order
from app.models.fulfilment import PostPurchaseCase
from app.models.platform import OutboxEvent, WorkItem
from app.models.policy import PolicyRuleVersion
from app.services.outbox_service import OutboxService
from app.services.work_queue_service import WorkQueueService
from app.workers import registry
from app.workers.runner import run_once
from tests.factories import (
    make_asset,
    make_case,
    make_hold,
    make_order,
    make_order_line,
    make_payment,
    make_quote,
    make_user,
    make_window,
)

BACKEND = Path(__file__).resolve().parents[1]


def test_migration_builds_every_table_on_sqlite(tmp_path: Path) -> None:
    db = tmp_path / "m.db"
    env = {"DATABASE_URL": f"sqlite:///{db.as_posix()}", "PATH": "/usr/bin:/bin"}
    out = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, env=env, capture_output=True, text=True
    )
    assert out.returncode == 0, out.stderr
    names = {r[0] for r in sqlite3.connect(db).execute("select name from sqlite_master where type='table'")}
    expected = {
        "app_user", "orders", "order_line", "fit_check", "capacity_window", "checkout_quote", "capacity_hold",
        "delivery_booking", "processed_partner_event", "payment_attempt", "notification_delivery",
        "job_sheet_version", "fulfilment_evidence", "asset", "post_purchase_case", "case_evidence",
        "policy_rule_version", "approved_policy_configuration", "policy_decision", "idempotency_record",
        "outbox_event", "work_item", "audit_log", "session", "data_rights_request",
    }
    assert expected <= names


def test_constraints_enforced(db_session: Session) -> None:
    order = make_order(db_session)
    make_order_line(db_session, order, serial_number="SN-1")
    with pytest.raises(IntegrityError):
        make_order_line(db_session, order, serial_number="SN-1")
    db_session.rollback()
    with pytest.raises(IntegrityError):
        make_order(db_session, total_minor=-1)
    db_session.rollback()
    with pytest.raises(IntegrityError):
        make_order(db_session, status="refunded")
    db_session.rollback()
    with pytest.raises(IntegrityError):
        make_window(db_session, remaining_capacity=-1)
    db_session.rollback()
    with pytest.raises(IntegrityError):
        make_payment(db_session, amount_minor=0)
    db_session.rollback()
    with pytest.raises(IntegrityError):
        make_case(db_session, reason="changed_mind")
    db_session.rollback()
    with pytest.raises(IntegrityError):
        db_session.add(
            PolicyRuleVersion(
                rule_id="r", version="1", is_locked=True, precedence=1, definition_json={}, rule_hash="h",
                legal_approved_at=None, effective_from=utcnow(),
            )
        )
        db_session.flush()
    db_session.rollback()


def test_foreign_keys_and_factories(db_session: Session) -> None:
    user = make_user(db_session)
    order = make_order(db_session, user)
    line = make_order_line(db_session, order)
    make_asset(db_session, line)
    quote = make_quote(db_session, user)
    make_hold(db_session, quote)
    assert db_session.scalar(select(PostPurchaseCase)) is None
    assert db_session.get(Order, order.id) is not None and db_session.get(CapacityWindow, quote.window_id)
    with pytest.raises(IntegrityError):
        make_order(db_session, customer=user, customer_id=99999)
    db_session.rollback()


def test_outbox_atomic_with_business_write(db_session: Session) -> None:
    OutboxService(db_session).publish(
        aggregate_type="order", aggregate_id="o1", event_type="order.created", payload={"x": 1}, correlation_id="c1"
    )
    db_session.rollback()
    assert db_session.scalar(select(OutboxEvent)) is None
    OutboxService(db_session).publish(
        aggregate_type="order", aggregate_id="o1", event_type="order.created", payload={"x": 1}, correlation_id="c1"
    )
    db_session.commit()
    assert db_session.scalar(select(OutboxEvent)).status == "ready"  # type: ignore[union-attr]


def test_outbox_lease_expiry_and_dispatch(db_session: Session) -> None:
    svc = OutboxService(db_session)
    svc.publish(aggregate_type="order", aggregate_id="o", event_type="order.created", payload={}, correlation_id="c")
    db_session.commit()
    first = svc.lease_batch()
    assert len(first) == 1 and svc.lease_batch() == []
    first[0].lease_expires_at = utcnow() - timedelta(seconds=1)
    db_session.commit()
    assert svc.release_expired() == 1
    seen: list[str] = []
    registry.register_event_handler("order.created", lambda _db, ev: seen.append(ev.event_type))
    stats = run_once(db_session)
    assert stats["events"] == 1 and seen == ["order.created"]
    assert db_session.scalar(select(OutboxEvent)).status == "dispatched"  # type: ignore[union-attr]


def test_outbox_handler_failure_dead_letters(db_session: Session) -> None:
    OutboxService(db_session).publish(
        aggregate_type="order", aggregate_id="o", event_type="order.created", payload={}, correlation_id="c"
    )
    db_session.commit()

    def boom(_db: Session, _ev: OutboxEvent) -> None:
        raise RuntimeError("x")

    registry.register_event_handler("order.created", boom)
    assert run_once(db_session)["dead_events"] == 1
    assert db_session.scalar(select(OutboxEvent)).status == "dead_letter"  # type: ignore[union-attr]


def test_work_queue_lease_retry_dead_letter(db_session: Session) -> None:
    q = WorkQueueService(db_session)
    item = q.enqueue("payment_capture", {"p": 1})
    db_session.commit()
    leased = q.lease_batch()
    assert len(leased) == 1 and leased[0].attempt_count == 1 and q.lease_batch() == []
    leased[0].lease_expires_at = utcnow() - timedelta(seconds=1)
    db_session.commit()
    assert q.sweep_expired() == 1
    db_session.refresh(item)
    assert item.status == "retryable_failure"
    for _ in range(10):
        got = q.lease_batch()
        if not got:
            break
        q.fail(got[0])
    db_session.refresh(item)
    assert item.status == "dead_letter" and item.attempt_count == 5
    with pytest.raises(AppError):
        q.enqueue("not_a_type", {})


def test_runner_work_handler_and_unknown(db_session: Session) -> None:
    q = WorkQueueService(db_session)
    q.enqueue("outbox_dispatch", {})
    q.enqueue("capacity_file_ingestion", {})
    db_session.commit()
    registry.register_work_handler("outbox_dispatch", lambda _db, _i: None)
    stats = run_once(db_session)
    assert stats["work"] == 1 and stats["failed_work"] == 1
    statuses = {w.work_type: w.status for w in db_session.scalars(select(WorkItem))}
    assert statuses == {"outbox_dispatch": "succeeded", "capacity_file_ingestion": "dead_letter"}
