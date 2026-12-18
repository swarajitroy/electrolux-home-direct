"""FR-007 over HTTP: reservation, roles, partner failure, job sheet enqueue."""
from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.platform import WorkItem
from app.routers.capacity import _tms
from app.workers.runner import run_once
from tests.test_order_integration import API, DANIEL, Hdrs, place_order, stubs


def test_reserve_then_worker_enqueues_job_sheet(client: TestClient, auth_headers: Hdrs, seeded: Session) -> None:
    stubs()
    h = auth_headers(DANIEL)
    order = place_order(client, seeded, h)
    url = f"{API}/orders/{order['id']}/capacity-reservations"
    assert client.post(url, headers=h).status_code == 400  # Idempotency-Key required
    r = client.post(url, headers={**h, "Idempotency-Key": "r1"})
    assert r.status_code == 201, r.text
    assert r.json()["order_status"] == "capacity_reserved" and r.json()["booking"]["status"] == "committed"
    assert client.post(url, headers={**h, "Idempotency-Key": "r1"}).json() == r.json()
    run_once(seeded)
    assert seeded.scalars(select(WorkItem).where(WorkItem.work_type == "job_sheet_delivery")).first() is not None
    for _ in range(3):
        run_once(seeded)
    detail = client.get(f"{API}/orders/{order['id']}", headers=h).json()
    assert detail["status"] == "job_sheet_issued"


def test_partner_failure_keeps_order_created(client: TestClient, auth_headers: Hdrs, seeded: Session) -> None:
    stubs()
    h = auth_headers(DANIEL)
    order = place_order(client, seeded, h)
    _tms.commit_mode = "timeout"
    try:
        r = client.post(f"{API}/orders/{order['id']}/capacity-reservations", headers={**h, "Idempotency-Key": "r1"})
    finally:
        _tms.commit_mode = "ok"
    assert r.status_code == 503
    detail = client.get(f"{API}/orders/{order['id']}", headers=h).json()
    assert detail["status"] == "created" and detail["booking"]["status"] == "failed"


def test_reserve_ownership(client: TestClient, auth_headers: Hdrs, seeded: Session) -> None:
    stubs()
    order = place_order(client, seeded, auth_headers(DANIEL))
    url = f"{API}/orders/{order['id']}/capacity-reservations"
    assert client.post(url, headers={**auth_headers("lena@homedirect.test"), "Idempotency-Key": "x"}).status_code == 403
    assert client.post(url, headers={**auth_headers("crew.lead@homedirect.test"), "Idempotency-Key": "x"}).status_code == 403
