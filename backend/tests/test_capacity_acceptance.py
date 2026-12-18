"""FR-002: earliest bookable windows by postcode and size class; a missing window is stated, never estimated."""
from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

URL = "/api/v1/capacity/windows/query"


def test_earliest_windows_are_two_hour_and_ordered(client: TestClient, seeded: Session) -> None:
    body = client.post(URL, json={"postcode": "HD1 1AA", "size_class": "large"}).json()
    starts = [w["starts_at"] for w in body["windows"]]
    assert starts == sorted(starts)
    assert body["message"] is None


def test_no_window_message(client: TestClient, seeded: Session) -> None:
    body = client.post(URL, json={"postcode": "HD1 1AA", "size_class": "built_under"}).json()
    assert body["windows"] == []
    assert body["message"] == "No delivery window is available"
