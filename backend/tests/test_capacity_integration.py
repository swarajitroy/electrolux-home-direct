from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.adapters.stubs.tms_capacity_stub import TmsCapacityStub
from app.main import app as fastapi_app
from app.models.commerce import CapacityWindow
from app.models.policy import ApprovedPolicyConfiguration, PolicyRuleVersion
from app.routers.capacity import get_tms_adapter
from app.seed import seed_database

URL = "/api/v1/capacity/windows/query"


@pytest.fixture
def tms() -> Iterator[TmsCapacityStub]:
    stub = TmsCapacityStub()
    fastapi_app.dependency_overrides[get_tms_adapter] = lambda: stub
    yield stub


def test_query_over_http_anonymous(client: TestClient, seeded: Session, tms: TmsCapacityStub) -> None:
    r = client.post(URL, json={"postcode": "HD1 1AA", "size_class": "compact", "services": ["delivery", "installation"]})
    assert r.status_code == 200, r.text
    windows = r.json()["windows"]
    assert len(windows) == 3
    assert {"id", "starts_at", "ends_at"} <= windows[0].keys()
    assert "remaining_capacity" not in windows[0]


def test_timeout_returns_503(client: TestClient, seeded: Session, tms: TmsCapacityStub) -> None:
    tms.mode = "timeout"
    r = client.post(URL, json={"postcode": "HD1 1AA", "size_class": "large"})
    assert r.status_code == 503
    assert r.json()["detail"] == "PARTNER_TIMEOUT"


def test_validation_error(client: TestClient) -> None:
    assert client.post(URL, json={"postcode": "!", "size_class": "large"}).status_code == 422


def test_no_writes(client: TestClient, seeded: Session, tms: TmsCapacityStub) -> None:
    before = seeded.scalar(select(func.sum(CapacityWindow.remaining_capacity)))
    client.post(URL, json={"postcode": "HD1 1AA", "size_class": "large"})
    seeded.expire_all()
    assert seeded.scalar(select(func.sum(CapacityWindow.remaining_capacity))) == before


def test_seed_idempotent(seeded: Session) -> None:
    def counts() -> tuple[int, int, int]:
        return (
            seeded.scalar(select(func.count()).select_from(CapacityWindow)) or 0,
            seeded.scalar(select(func.count()).select_from(ApprovedPolicyConfiguration)) or 0,
            seeded.scalar(select(func.count()).select_from(PolicyRuleVersion)) or 0,
        )

    before = counts()
    assert before == (9, 5, 2)  # 6 live windows + 3 history windows for the sample orders
    seed_database(seeded)
    assert counts() == before
