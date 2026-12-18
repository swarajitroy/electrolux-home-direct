"""FR-007 acceptance: the last remaining slot is never double-booked."""
from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.commerce import CapacityWindow, DeliveryBooking
from tests.test_order_integration import API, DANIEL, Hdrs, place_order, stubs


def test_last_slot_second_order_gets_409(client: TestClient, auth_headers: Hdrs, seeded: Session) -> None:
    stubs()
    h = auth_headers(DANIEL)
    first = place_order(client, seeded, h, "a1")
    second = place_order(client, seeded, h, "a2")
    window_id = first["booking"]["window_id"]  # type: ignore[index]
    window = seeded.get(CapacityWindow, __import__("uuid").UUID(window_id))
    assert window is not None
    window.remaining_capacity = 1
    seeded.commit()
    ok = client.post(f"{API}/orders/{first['id']}/capacity-reservations", headers={**h, "Idempotency-Key": "r1"})
    assert ok.status_code == 201
    lost = client.post(f"{API}/orders/{second['id']}/capacity-reservations", headers={**h, "Idempotency-Key": "r2"})
    assert lost.status_code == 409 and lost.json()["detail"] == "CAPACITY_UNAVAILABLE"
    seeded.expire_all()
    assert seeded.get(CapacityWindow, window.id).remaining_capacity == 0  # type: ignore[union-attr]
    statuses = {b.status for b in seeded.scalars(select(DeliveryBooking).where(DeliveryBooking.window_id == window.id))}
    assert {"committed", "failed"} <= statuses
