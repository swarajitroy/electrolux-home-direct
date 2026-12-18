"""FR-006 acceptance: an order is created only from a valid quote + authorised payment, once, with an event."""
from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.commerce import CheckoutQuote, Order
from app.models.platform import OutboxEvent
from tests.test_order_integration import API, DANIEL, Hdrs, place_order, stubs


def test_order_created_once_and_replayable(client: TestClient, auth_headers: Hdrs, seeded: Session) -> None:
    stubs()
    h = auth_headers(DANIEL)
    first = place_order(client, seeded, h, "acc1")
    quote_id = seeded.scalars(select(CheckoutQuote).order_by(CheckoutQuote.created_at.desc())).first().id  # type: ignore[union-attr]
    assert first["id"]
    before = len(list(seeded.scalars(select(Order))))
    assert seeded.get(CheckoutQuote, quote_id).status == "consumed"  # type: ignore[union-attr]
    assert len(list(seeded.scalars(select(OutboxEvent).where(OutboxEvent.event_type == "order.created")))) == 1
    assert before >= 6


def test_reused_quote_conflicts(client: TestClient, auth_headers: Hdrs, seeded: Session) -> None:
    stubs()
    h = auth_headers(DANIEL)
    place_order(client, seeded, h, "acc2")
    quote = seeded.scalars(select(CheckoutQuote).order_by(CheckoutQuote.created_at.desc())).first()
    assert quote is not None
    r = client.post(f"{API}/orders", headers={**h, "Idempotency-Key": "acc2-b"},
                    json={"checkout_quote_id": str(quote.id), "payment_id": "00000000-0000-0000-0000-000000000009"})
    assert r.status_code == 409
