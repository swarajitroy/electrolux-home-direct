"""FR-015: damage report intake over HTTP."""
from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.stubs.evidence_storage_stub import LocalEvidenceStorage
from app.main import app as fastapi_app
from app.models.user import User
from app.routers.evidence import get_evidence_storage
from tests.factories import make_order, make_order_line

URL = "/api/v1/damage-cases"
JPEG = b"\xff\xd8\xff\xe0jpeg"


@pytest.fixture(autouse=True)
def storage(tmp_path: Path) -> Iterator[LocalEvidenceStorage]:
    store = LocalEvidenceStorage(tmp_path / "ev")
    fastapi_app.dependency_overrides[get_evidence_storage] = lambda: store
    yield store


def _line(db: Session, email: str = "daniel@homedirect.test"):  # type: ignore[no-untyped-def]
    user = db.scalar(select(User).where(User.email == email))
    assert user is not None
    return make_order_line(db, make_order(db, user), sku="FRIDGE-FF-600")


def _photo(client: TestClient, h: dict[str, str]) -> str:
    files = {"file": ("a.jpg", JPEG, "image/jpeg")}
    return str(client.post("/api/v1/evidence/uploads", files=files, headers=h).json()["reference"])


def test_anonymous_401(client: TestClient) -> None:
    assert client.post(URL, json={}).status_code == 401


def test_submit_and_idempotent_replay_and_reuse(client: TestClient, auth_headers, seeded: Session) -> None:  # type: ignore[no-untyped-def]
    h = auth_headers("daniel@homedirect.test")
    line = _line(seeded)
    body = {"order_line_id": str(line.id), "photo_references": [_photo(client, h)]}
    r1 = client.post(URL, json=body, headers={**h, "Idempotency-Key": "abc"})
    assert r1.status_code == 201, r1.text
    data = r1.json()
    assert data["reference"].startswith("HD-CASE-") and data["photo_count"] == 1
    assert data["item_name"] == "Frost-free fridge freezer" and data["order_reference"].startswith("HD-SAMPLE-")
    r2 = client.post(URL, json=body, headers={**h, "Idempotency-Key": "abc"})
    assert r2.json()["id"] == data["id"]
    other = {**body, "description": "different"}
    assert client.post(URL, json=other, headers={**h, "Idempotency-Key": "abc"}).status_code == 409
    assert client.post(URL, json=body, headers=h).status_code == 400  # key required
    got = client.get(f"{URL}/{data['id']}", headers=h)
    assert got.status_code == 200 and got.json()["reference"] == data["reference"]


def test_web_without_photo_rejected(client: TestClient, auth_headers, seeded: Session) -> None:  # type: ignore[no-untyped-def]
    h = auth_headers("daniel@homedirect.test")
    r = client.post(URL, json={"order_line_id": str(_line(seeded).id)}, headers={**h, "Idempotency-Key": "k"})
    assert r.status_code == 400


def test_care_on_behalf_without_photos(client: TestClient, auth_headers, seeded: Session) -> None:  # type: ignore[no-untyped-def]
    line = _line(seeded)
    care = auth_headers("sara.care@homedirect.test")
    r = client.post(URL, json={"order_line_id": str(line.id)}, headers={**care, "Idempotency-Key": "c1"})
    assert r.status_code == 201 and r.json()["channel"] == "care" and r.json()["photo_count"] == 0
    owner = auth_headers("daniel@homedirect.test")
    assert client.get(f"{URL}/{r.json()['id']}", headers=owner).status_code == 200


def test_ownership_403_and_read_403(client: TestClient, auth_headers, seeded: Session) -> None:  # type: ignore[no-untyped-def]
    line = _line(seeded)
    lena = auth_headers("lena@homedirect.test")
    ref = _photo(client, lena)
    body = {"order_line_id": str(line.id), "photo_references": [ref]}
    r = client.post(URL, json=body, headers={**lena, "Idempotency-Key": "x"})
    assert r.status_code == 403
    care = auth_headers("sara.care@homedirect.test")
    case_id = client.post(URL, json={"order_line_id": str(line.id)}, headers={**care, "Idempotency-Key": "y"}).json()["id"]
    assert client.get(f"{URL}/{case_id}", headers=lena).status_code == 403
    assert client.get(f"{URL}/00000000-0000-0000-0000-000000000009", headers=lena).status_code == 404
