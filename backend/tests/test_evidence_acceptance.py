"""Evidence upload validation, private storage and short-lived signed URLs."""
from __future__ import annotations

import hashlib
import time
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient

from app.adapters.stubs.evidence_storage_stub import LocalEvidenceStorage
from app.main import app as fastapi_app
from app.routers.evidence import get_evidence_storage

JPEG = b"\xff\xd8\xff\xe0fakejpegbytes"


@pytest.fixture(autouse=True)
def storage(tmp_path: Path) -> Iterator[LocalEvidenceStorage]:
    store = LocalEvidenceStorage(tmp_path / "ev")
    fastapi_app.dependency_overrides[get_evidence_storage] = lambda: store
    yield store


def _upload(client: TestClient, headers: dict[str, str], data: bytes = JPEG, ctype: str = "image/jpeg"):  # type: ignore[no-untyped-def]
    return client.post("/api/v1/evidence/uploads", files={"file": ("a.jpg", data, ctype)}, headers=headers)


def test_upload_requires_auth(client: TestClient) -> None:
    assert client.post("/api/v1/evidence/uploads", files={"file": ("a.jpg", JPEG, "image/jpeg")}).status_code == 401


def test_upload_checksum_and_opaque_reference(client: TestClient, auth_headers, storage) -> None:  # type: ignore[no-untyped-def]
    r = _upload(client, auth_headers("daniel@homedirect.test"))
    assert r.status_code == 201
    body = r.json()
    assert body["sha256"] == hashlib.sha256(JPEG).hexdigest()
    assert body["reference"].startswith("ev-") and "/" not in body["reference"]
    assert storage.read(body["reference"]) == JPEG


def test_upload_validation(client: TestClient, auth_headers, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    h = auth_headers("daniel@homedirect.test")
    assert _upload(client, h, ctype="application/pdf").status_code == 400
    assert _upload(client, h, data=b"").status_code == 400
    monkeypatch.setenv("EVIDENCE_MAX_BYTES", "10")
    from app.config import reset_settings_cache

    reset_settings_cache()
    try:
        assert _upload(client, h, data=b"x" * 11).status_code == 400
    finally:
        monkeypatch.delenv("EVIDENCE_MAX_BYTES")
        reset_settings_cache()


def test_signed_url_owner_care_and_other(client: TestClient, auth_headers) -> None:  # type: ignore[no-untyped-def]
    owner = auth_headers("daniel@homedirect.test")
    ref = _upload(client, owner).json()["reference"]
    url_resp = client.get(f"/api/v1/evidence/{ref}/url", headers=owner)
    assert url_resp.status_code == 200
    assert client.get(f"/api/v1/evidence/{ref}/url", headers=auth_headers("sara.care@homedirect.test")).status_code == 200
    assert client.get(f"/api/v1/evidence/{ref}/url", headers=auth_headers("lena@homedirect.test")).status_code == 403
    assert client.get("/api/v1/evidence/ev-" + "0" * 32 + "/url", headers=owner).status_code == 404
    assert client.get(f"/api/v1/evidence/{ref}/url").status_code == 401
    link = url_resp.json()["url"]
    got = client.get(link)
    assert got.status_code == 200 and got.content == JPEG
    assert "no-store" in got.headers["cache-control"]


def test_signed_url_expiry_and_tamper(client: TestClient, auth_headers) -> None:  # type: ignore[no-untyped-def]
    owner = auth_headers("daniel@homedirect.test")
    ref = _upload(client, owner).json()["reference"]
    link = client.get(f"/api/v1/evidence/{ref}/url", headers=owner).json()["url"]
    q = parse_qs(urlparse(link).query)
    path = f"/api/v1/evidence/{ref}/content"
    tampered = client.get(path, params={"expires": int(q["expires"][0]) + 999, "signature": q["signature"][0]})
    assert tampered.status_code == 401
    from app.services.evidence_service import _sign

    past = int(time.time()) - 5
    expired = client.get(path, params={"expires": past, "signature": _sign(ref, past)})
    assert expired.status_code == 401
