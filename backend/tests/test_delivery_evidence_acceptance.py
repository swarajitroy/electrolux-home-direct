# ruff: noqa: E501
"""FR-013 acceptance: proof of delivery then delivered, with capture only at the approved event."""
from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.stubs.evidence_storage_stub import LocalEvidenceStorage
from app.main import app as fastapi_app
from app.models.platform import OutboxEvent
from app.routers.evidence import get_evidence_storage
from tests.factories import make_order, make_payment

CREW = "crew.lead@homedirect.test"


@pytest.fixture
def storage(tmp_path: Path) -> Iterator[LocalEvidenceStorage]:
    st = LocalEvidenceStorage(tmp_path)
    fastapi_app.dependency_overrides[get_evidence_storage] = lambda: st
    yield st
    fastapi_app.dependency_overrides.pop(get_evidence_storage, None)


def test_delivery_requests_capture_and_publishes(client: TestClient, seeded: Session, auth_headers: Callable[[str], dict[str, str]], storage: LocalEvidenceStorage) -> None:
    order = make_order(seeded, status="dispatched")
    pay = make_payment(seeded, order)
    seeded.commit()
    p = storage.put(b"a", "image/jpeg", 1, "0" * 64).reference
    s = storage.put(b"b", "image/png", 1, "1" * 64).reference
    body = {"photo_references": [p], "signature_reference": s, "haul_away_status": "collected"}
    r = client.post(f"/api/v1/orders/{order.id}/delivery-evidence", json=body, headers=auth_headers(CREW))
    assert r.status_code == 201 and r.json()["capture_requested"] is True
    seeded.refresh(pay)
    assert pay.status == "capture_pending"
    types = {e.event_type for e in seeded.scalars(select(OutboxEvent)).all()}
    assert {"delivery.evidence_recorded", "payment.capture_requested"} <= types
    again = client.post(f"/api/v1/orders/{order.id}/delivery-evidence", json=body, headers=auth_headers(CREW))
    assert again.status_code == 201 and again.json()["idempotent_replay"] is True
