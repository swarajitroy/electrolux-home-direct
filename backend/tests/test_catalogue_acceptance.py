"""FR-001: postcode entry, fits-my-space filter, guardrail-suppressed offers, anonymous access."""
from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.adapters.stubs.pim_stub import DEFAULT_PRODUCTS, PimStub
from app.config import get_settings
from app.main import app as fastapi_app
from app.routers.catalogue import get_pim_adapter

URL = "/api/v1/catalogue/eligibility"


@pytest.fixture
def pim() -> Iterator[PimStub]:
    stub = PimStub()
    fastapi_app.dependency_overrides[get_pim_adapter] = lambda: stub
    yield stub


def body(**extra: object) -> dict[str, object]:
    return {"postcode": "HD1 1AA", "market": get_settings().MARKET, **extra}


def test_anonymous_gets_offers(client: TestClient, seeded: Session, pim: PimStub) -> None:
    r = client.post(URL, json=body())
    assert r.status_code == 200, r.text
    data = r.json()
    assert set(data) == {"offers", "guardrail_version", "filter_counts", "hidden_count"}
    assert len(data["offers"]) == 5
    offer = next(o for o in data["offers"] if o["sku"] == "FRIDGE-FF-600")
    assert offer["price_minor"] == 129900
    expected = {"name", "model_reference", "category", "size_class", "attributes", "currency", "fits_space", "earliest_window"}
    assert expected <= offer.keys()


def test_fits_my_space_filter(client: TestClient, seeded: Session, pim: PimStub) -> None:
    data = client.post(URL, json=body(dimensions={"width": 520, "height": 900, "depth": 560}, filter="fits_space")).json()
    assert [o["sku"] for o in data["offers"]] == ["FRIDGE-CMP-50"]
    assert data["filter_counts"] == {"all": 5, "fits_space": 1, "compact": 1}


def test_below_floor_hidden_and_counted(client: TestClient, seeded: Session, pim: PimStub) -> None:
    pim.products = [replace(p, price_minor=p.price_minor - 1) if p.sku == "DISH-BU-60" else p for p in DEFAULT_PRODUCTS]
    data = client.post(URL, json=body()).json()
    assert data["hidden_count"] == 1
    assert "DISH-BU-60" not in [o["sku"] for o in data["offers"]]


def test_unknown_postcode(client: TestClient, seeded: Session, pim: PimStub) -> None:
    assert client.post(URL, json=body(postcode="ZZ9 9ZZ")).json()["offers"] == []


def test_validation(client: TestClient, pim: PimStub) -> None:
    assert client.post(URL, json={"postcode": "H", "market": "X"}).status_code == 422


def test_pim_timeout_503(client: TestClient, seeded: Session, pim: PimStub) -> None:
    pim.mode = "timeout"
    r = client.post(URL, json=body())
    assert r.status_code == 503 and r.json()["detail"] == "PARTNER_TIMEOUT"
