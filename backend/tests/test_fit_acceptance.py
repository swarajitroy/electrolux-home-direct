"""FR-003: fit result is stored and advisory; it never blocks."""
from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.commerce import FitCheck
from app.models.user import User
from tests.factories import make_order, make_order_line

URL = "/api/v1/fit-checks"
BASE = {"sku": "FRIDGE-FF-600", "cutout_width_mm": 600, "cutout_height_mm": 1850, "cutout_depth_mm": 640}


def test_anonymous_gets_401(client: TestClient) -> None:
    assert client.post(URL, json=BASE).status_code == 401


def test_three_results_never_block(client: TestClient, auth_headers, seeded: Session) -> None:  # type: ignore[no-untyped-def]
    h = auth_headers("daniel@homedirect.test")
    cases = [
        (BASE, "fits"),
        ({**BASE, "door_swing_clear": False}, "fits_with_kit"),
        ({**BASE, "cutout_width_mm": 400}, "does_not_fit"),
    ]
    for body, expected in cases:
        r = client.post(URL, json=body, headers=h)
        assert r.status_code == 201, r.text
        assert r.json()["result"] == expected
    assert len(seeded.scalars(select(FitCheck)).all()) == 3


def test_links_to_owned_order_line_and_rejects_foreign(client: TestClient, auth_headers, seeded: Session) -> None:  # type: ignore[no-untyped-def]
    h = auth_headers("daniel@homedirect.test")
    daniel = seeded.scalar(select(User).where(User.email == "daniel@homedirect.test"))
    assert daniel is not None
    mine = make_order_line(seeded, make_order(seeded, daniel), sku="FRIDGE-FF-600")
    theirs = make_order_line(seeded, make_order(seeded), sku="FRIDGE-FF-600")
    ok = client.post(URL, json={**BASE, "order_line_id": str(mine.id)}, headers=h)
    assert ok.status_code == 201 and ok.json()["order_line_id"] == str(mine.id)
    again = client.post(URL, json={**BASE, "order_line_id": str(mine.id), "cutout_width_mm": 300}, headers=h)
    assert again.json()["result"] == "does_not_fit"
    assert client.post(URL, json={**BASE, "order_line_id": str(theirs.id)}, headers=h).status_code == 403


def test_unknown_sku_and_validation(client: TestClient, auth_headers, seeded: Session) -> None:  # type: ignore[no-untyped-def]
    h = auth_headers("daniel@homedirect.test")
    assert client.post(URL, json={**BASE, "sku": "NOPE"}, headers=h).status_code == 404
    assert client.post(URL, json={**BASE, "cutout_width_mm": -1}, headers=h).status_code == 422
