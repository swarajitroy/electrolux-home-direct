# ruff: noqa: E501
"""Cross-feature acceptance: the purchase-to-delivery chain over HTTP with the worker between steps."""
from __future__ import annotations

import uuid
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.adapters.stubs.evidence_storage_stub import LocalEvidenceStorage
from app.config import get_settings
from app.main import app as fastapi_app
from app.models.commerce import NotificationDelivery, Order, OrderLine, PaymentAttempt
from app.models.fulfilment import Asset, JobSheetVersion
from app.models.platform import OutboxEvent, WorkItem
from app.models.policy import PolicyRuleVersion
from app.routers.evidence import get_evidence_storage
from app.workers.runner import run_once

API = "/api/v1"
DANIEL = "daniel@homedirect.test"
CREW = "crew.lead@homedirect.test"
CARE = "sara.care@homedirect.test"
JPEG = b"\xff\xd8\xff\xe0fakejpegbytes"
Hdrs = Callable[[str], dict[str, str]]


@pytest.fixture
def storage(tmp_path: Path) -> Iterator[LocalEvidenceStorage]:
    st = LocalEvidenceStorage(tmp_path)
    fastapi_app.dependency_overrides[get_evidence_storage] = lambda: st
    yield st


def _drain(db: Session, rounds: int = 4) -> None:
    for _ in range(rounds):
        run_once(db)


def _quote(client: TestClient, h: dict[str, str], services: dict[str, bool] | None = None) -> dict[str, Any]:
    offers = client.post(f"{API}/catalogue/eligibility", json={"postcode": "HD1 1AA", "market": get_settings().MARKET}).json()["offers"]
    offer = next(o for o in offers if o["earliest_window"])
    win = client.post(f"{API}/capacity/windows/query", json={"postcode": "HD1 1AA", "size_class": offer["size_class"]}).json()
    assert win["windows"]
    r = client.post(
        f"{API}/checkout/quotes", headers=h,
        json={"postcode": "HD1 1AA", "sku": offer["sku"], "window_id": win["windows"][0]["id"], "services": services or {}},
    )
    assert r.status_code == 201, r.text
    body: dict[str, Any] = r.json()
    return body


def _authorize(client: TestClient, h: dict[str, str], quote: dict[str, Any], token: str, key: str) -> Any:
    total = quote["amounts"]["total_minor"]
    return client.post(
        f"{API}/payments/authorizations", headers={**h, "Idempotency-Key": key},
        json={"checkout_quote_id": quote["id"], "payment_token": token, "amount_minor": total, "currency": quote["amounts"]["currency"]},
    )


def _upload(client: TestClient, h: dict[str, str]) -> str:
    r = client.post(f"{API}/evidence/uploads", files={"file": ("a.jpg", JPEG, "image/jpeg")}, headers=h)
    assert r.status_code == 201, r.text
    return str(r.json()["reference"])


def _place(client: TestClient, h: dict[str, str]) -> dict[str, Any]:
    quote = _quote(client, h)
    pay = _authorize(client, h, quote, "tok_test_approve", "pay-1")
    assert pay.status_code == 201, pay.text
    body = {"checkout_quote_id": quote["id"], "payment_id": pay.json()["id"]}
    order = client.post(f"{API}/orders", headers={**h, "Idempotency-Key": "ord-1"}, json=body)
    assert order.status_code == 201, order.text
    o: dict[str, Any] = order.json()
    res = client.post(f"{API}/orders/{o['id']}/capacity-reservations", headers={**h, "Idempotency-Key": "res-1"}, json={})
    assert res.status_code == 201, res.text
    return o


def test_purchase_to_delivery_chain(client: TestClient, seeded: Session, auth_headers: Hdrs, storage: LocalEvidenceStorage) -> None:
    daniel, crew, care = auth_headers(DANIEL), auth_headers(CREW), auth_headers(CARE)
    order = _place(client, daniel)
    assert order["reference"].startswith("HD-")
    oid = order["id"]

    _drain(seeded)  # capacity.reserved -> job sheet -> work item -> TMS
    sheet = client.get(f"{API}/orders/{oid}/job-sheet", headers=crew).json()
    assert sheet["versions"], sheet
    assert client.get(f"{API}/orders/{oid}", headers=daniel).json()["status"] == "job_sheet_issued"

    serial = "SAMPLE-SN-E2E1"
    scan = client.post(f"{API}/orders/{oid}/dispatch-scans", headers=crew, json={"serial_number": serial})
    assert scan.status_code == 201, scan.text
    _drain(seeded)
    asset = client.get(f"{API}/orders/{oid}/asset", headers=care).json()["asset"]
    assert asset["serial_number"] == serial and asset["registration_status"] == "registered"

    # Capture is not crew-controlled and has not happened yet (capture event is delivery).
    pay = seeded.scalars(select(PaymentAttempt).where(PaymentAttempt.order_id == uuid.UUID(oid))).all()
    assert pay and all(p.status == "authorized" for p in pay)
    assert client.post(f"{API}/payments/{pay[0].id}/capture", headers=crew, json={}).status_code == 403

    # Incomplete evidence leaves the order undelivered.
    bad = client.post(f"{API}/orders/{oid}/delivery-evidence", headers=crew, json={"photo_references": []})
    assert bad.status_code == 409 and bad.json()["detail"]["code"] == "EVIDENCE_INCOMPLETE"
    assert client.get(f"{API}/orders/{oid}", headers=daniel).json()["status"] == "dispatched"

    done = client.post(
        f"{API}/orders/{oid}/delivery-evidence", headers=crew,
        json={"photo_references": [_upload(client, crew)], "signature_reference": _upload(client, crew), "haul_away_status": "collected"},
    )
    assert done.status_code == 201, done.text
    _drain(seeded)

    status = client.get(f"{API}/orders/{oid}/status", headers=daniel).json()
    assert status["delivered_at"] and status["payment_label"] == "Paid"
    assert "certificate" not in str(status).lower()
    kinds = {e.event_type for e in seeded.scalars(select(OutboxEvent))}
    assert {"order.created", "capacity.reserved", "order.dispatched", "delivery.evidence_recorded", "order.delivered"} <= kinds
    assert seeded.scalars(select(JobSheetVersion).where(JobSheetVersion.order_id == uuid.UUID(oid))).first()
    assert seeded.scalars(select(Asset).where(Asset.serial_number == serial)).one().registration_status == "registered"
    delivered = [d for d in seeded.scalars(select(NotificationDelivery)) if d.kind == "delivered" and str(d.order_id) == oid]
    assert len(delivered) == 1


def test_idempotency_matrix(client: TestClient, seeded: Session, auth_headers: Hdrs, storage: LocalEvidenceStorage) -> None:
    daniel = auth_headers(DANIEL)
    quote = _quote(client, daniel)
    a = _authorize(client, daniel, quote, "tok_test_approve", "k")
    b = _authorize(client, daniel, quote, "tok_test_approve", "k")
    assert a.status_code == b.status_code == 201 and a.json() == b.json()
    assert seeded.scalar(select(func.count()).select_from(PaymentAttempt).where(PaymentAttempt.provider_reference == a.json()["provider_reference"])) == 1

    body = {"checkout_quote_id": quote["id"], "payment_id": a.json()["id"]}
    o1 = client.post(f"{API}/orders", headers={**daniel, "Idempotency-Key": "o"}, json=body)
    o2 = client.post(f"{API}/orders", headers={**daniel, "Idempotency-Key": "o"}, json=body)
    assert o1.status_code == o2.status_code == 201 and o1.json() == o2.json()
    other = client.post(f"{API}/orders", headers={**daniel, "Idempotency-Key": "o"}, json={**body, "payment_id": str(uuid.uuid4())})
    assert other.status_code == 409 and other.json()["detail"] == "IDEMPOTENCY_KEY_REUSED"

    oid = o1.json()["id"]
    r1 = client.post(f"{API}/orders/{oid}/capacity-reservations", headers={**daniel, "Idempotency-Key": "r"}, json={})
    r2 = client.post(f"{API}/orders/{oid}/capacity-reservations", headers={**daniel, "Idempotency-Key": "r"}, json={})
    assert r1.status_code == r2.status_code == 201 and r1.json() == r2.json()

    line = seeded.scalars(select(OrderLine).where(OrderLine.order_id == uuid.UUID(oid))).one()
    ref = _upload(client, daniel)
    case = {"order_line_id": str(line.id), "reason": "damaged", "description": "The door is dented", "photo_references": [ref]}
    c1 = client.post(f"{API}/damage-cases", headers={**daniel, "Idempotency-Key": "c"}, json=case)
    c2 = client.post(f"{API}/damage-cases", headers={**daniel, "Idempotency-Key": "c"}, json=case)
    assert c1.status_code == c2.status_code == 201 and c1.json() == c2.json()
    c3 = client.post(f"{API}/damage-cases", headers={**daniel, "Idempotency-Key": "c"}, json={**case, "description": "other"})
    assert c3.status_code == 409 and c3.json()["detail"] == "IDEMPOTENCY_KEY_REUSED"


def test_outbox_and_work_queue_written_with_the_state_change(client: TestClient, seeded: Session, auth_headers: Hdrs, storage: LocalEvidenceStorage) -> None:
    daniel, crew = auth_headers(DANIEL), auth_headers(CREW)
    o = _place(client, daniel)
    _drain(seeded)
    before = seeded.scalar(select(func.count()).select_from(OutboxEvent)) or 0
    # A rejected scan changes nothing: no state, no event, no work item.
    works = seeded.scalar(select(func.count()).select_from(WorkItem)) or 0
    bad = client.post(f"{API}/orders/{o['id']}/dispatch-scans", headers=crew, json={"serial_number": "BAD"})
    assert bad.status_code == 422
    assert (seeded.scalar(select(func.count()).select_from(OutboxEvent)) or 0) == before
    assert (seeded.scalar(select(func.count()).select_from(WorkItem)) or 0) == works
    # A good scan commits the status, the outbox event and the work item together.
    ok = client.post(f"{API}/orders/{o['id']}/dispatch-scans", headers=crew, json={"serial_number": "SAMPLE-SN-ATOM1"})
    assert ok.status_code == 201
    seeded.expire_all()
    assert seeded.scalars(select(Order).where(Order.id == uuid.UUID(o["id"]))).one().status == "dispatched"
    assert any(e.event_type == "order.dispatched" and e.aggregate_id and str(e.aggregate_id) == o["id"] for e in seeded.scalars(select(OutboxEvent)))
    assert any(w.work_type == "asset_registration" for w in seeded.scalars(select(WorkItem)))


def test_locked_rule_precedence_and_execution_unavailable(client: TestClient, seeded: Session, auth_headers: Hdrs) -> None:
    care = auth_headers(CARE)
    locked = seeded.scalars(select(PolicyRuleVersion).where(PolicyRuleVersion.is_locked.is_(True))).all()
    assert locked
    from app.models.fulfilment import PostPurchaseCase

    for ref, outcome in (("HD-CASE-SEED0001", "remedy_eligible"), ("HD-CASE-SEED0003", "ineligible")):
        case = seeded.scalars(select(PostPurchaseCase).where(PostPurchaseCase.reference == ref)).one()
        r = client.post(f"{API}/damage-cases/{case.id}/evaluations", headers=care, json={"channel": "care"})
        assert r.status_code == 201 or r.status_code == 200, r.text
        body = r.json()
        assert body["execution_available"] is False and body["outcome"] == outcome
        assert not ({"remedy", "schedule", "confirm", "actions"} & set(body))
        web = client.post(f"{API}/damage-cases/{case.id}/evaluations", headers=auth_headers(DANIEL), json={"channel": "web"})
        assert web.json()["outcome"] == outcome and web.json()["execution_available"] is False


def test_photo_less_customer_report_rejected_care_allowed(client: TestClient, seeded: Session, auth_headers: Hdrs) -> None:
    line = seeded.scalars(select(OrderLine).join(Order).where(Order.reference == "HD-SAMPLE-0002")).one()
    case = {"order_line_id": str(line.id), "reason": "damaged", "description": "dent", "photo_references": []}
    assert client.post(f"{API}/damage-cases", headers={**auth_headers(DANIEL), "Idempotency-Key": "p1"}, json=case).status_code in (400, 422)
    r = client.post(f"{API}/damage-cases", headers={**auth_headers(CARE), "Idempotency-Key": "p2"}, json=case)
    assert r.status_code == 201, r.text
    assert r.json()["channel"] == "care"
