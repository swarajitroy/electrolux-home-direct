# ruff: noqa: E501
from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.stubs.evidence_storage_stub import LocalEvidenceStorage
from app.main import app as fastapi_app
from app.models.commerce import Order
from app.models.platform import WorkItem
from app.routers.evidence import get_evidence_storage
from app.workers import registry
from tests.factories import make_order, make_order_line

CREW = "crew.lead@homedirect.test"
Headers = Callable[[str], dict[str, str]]


@pytest.fixture
def storage(tmp_path: Path) -> Iterator[LocalEvidenceStorage]:
    st = LocalEvidenceStorage(tmp_path)
    fastapi_app.dependency_overrides[get_evidence_storage] = lambda: st
    yield st
    fastapi_app.dependency_overrides.pop(get_evidence_storage, None)


def _refs(st: LocalEvidenceStorage, n: int) -> list[str]:
    return [st.put(b"img", "image/jpeg", 1, f"{i:064d}").reference for i in range(n)]


def test_crew_posts_complete_evidence_then_reads_it(client: TestClient, seeded: Session, auth_headers: Headers, storage: LocalEvidenceStorage) -> None:
    order = make_order(seeded, status="dispatched")
    make_order_line(seeded, order, serial_number="SAMPLE-SN-9001")
    seeded.commit()
    refs = _refs(storage, 3)
    body = {"photo_references": refs[:2], "signature_reference": refs[2], "haul_away_status": "collected"}
    r = client.post(f"/api/v1/orders/{order.id}/delivery-evidence", json=body, headers=auth_headers(CREW))
    assert r.status_code == 201, r.text
    assert r.json()["order_status"] == "delivered"
    seeded.refresh(order)
    assert order.status == "delivered"
    g = client.get(f"/api/v1/orders/{order.id}/evidence", headers=auth_headers(CREW))
    assert g.status_code == 200
    data = g.json()
    assert data["photo_count"] == 2 and data["signature_captured"] is True and data["evidence_complete"] is True
    assert data["haul_away_status"] == "collected" and data["dispatch_serial_status"].startswith("scanned")


def test_incomplete_returns_409_detail_and_no_state_change(client: TestClient, seeded: Session, auth_headers: Headers, storage: LocalEvidenceStorage) -> None:
    order = make_order(seeded, status="dispatched")
    seeded.commit()
    r = client.post(f"/api/v1/orders/{order.id}/delivery-evidence", json={"haul_away_status": "exceptioned"}, headers=auth_headers(CREW))
    assert r.status_code == 409
    assert r.json()["detail"] == {"code": "EVIDENCE_INCOMPLETE", "missing": ["photos", "signature", "haul_away_reason"]}
    seeded.refresh(order)
    assert order.status == "dispatched"


def test_missing_signature_only(client: TestClient, seeded: Session, auth_headers: Headers, storage: LocalEvidenceStorage) -> None:
    order = make_order(seeded, status="dispatched")
    seeded.commit()
    body = {"photo_references": _refs(storage, 1), "haul_away_status": "not_requested"}
    r = client.post(f"/api/v1/orders/{order.id}/delivery-evidence", json=body, headers=auth_headers(CREW))
    assert r.status_code == 409 and r.json()["detail"]["missing"] == ["signature"]


def test_crew_only(client: TestClient, seeded: Session, auth_headers: Headers, storage: LocalEvidenceStorage) -> None:
    order = make_order(seeded, status="dispatched")
    seeded.commit()
    for email in ("daniel@homedirect.test", "sara.care@homedirect.test"):
        assert client.post(f"/api/v1/orders/{order.id}/delivery-evidence", json={}, headers=auth_headers(email)).status_code == 403
    assert client.post(f"/api/v1/orders/{order.id}/delivery-evidence", json={}).status_code == 401


def test_read_access(client: TestClient, seeded: Session, auth_headers: Headers) -> None:
    order = seeded.scalars(select(Order).where(Order.reference == "HD-SAMPLE-0002")).one()
    for email in ("daniel@homedirect.test", "sara.care@homedirect.test", CREW):
        assert client.get(f"/api/v1/orders/{order.id}/evidence", headers=auth_headers(email)).status_code == 200
    assert client.get(f"/api/v1/orders/{order.id}/evidence", headers=auth_headers("lena@homedirect.test")).status_code == 403
    assert client.get(f"/api/v1/orders/{order.id}/evidence").status_code == 401


def test_seed_orders(client: TestClient, seeded: Session, auth_headers: Headers) -> None:
    for ref, complete in (("HD-SAMPLE-0002", True), ("HD-SAMPLE-0004", False)):
        order = seeded.scalars(select(Order).where(Order.reference == ref)).one()
        data = client.get(f"/api/v1/orders/{order.id}/evidence", headers=auth_headers(CREW)).json()
        assert data["evidence_complete"] is complete


def test_evidence_processing_handler_runs(client: TestClient, seeded: Session, auth_headers: Headers, storage: LocalEvidenceStorage) -> None:
    order = make_order(seeded, status="dispatched")
    seeded.commit()
    refs = _refs(storage, 2)
    body = {"photo_references": refs[:1], "signature_reference": refs[1], "haul_away_status": "collected"}
    assert client.post(f"/api/v1/orders/{order.id}/delivery-evidence", json=body, headers=auth_headers(CREW)).status_code == 201
    item = seeded.scalars(select(WorkItem).where(WorkItem.work_type == "evidence_processing")).one()
    handler = registry.work_handler("evidence_processing")
    assert handler is not None
    handler(seeded, item)
