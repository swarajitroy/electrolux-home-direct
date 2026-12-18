"""FR-005 / FR-011 acceptance through the HTTP API."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.stubs.sandbox_psp import SandboxPspAdapter
from app.core.security import hash_password
from app.main import app
from app.models.commerce import PaymentAttempt
from app.models.user import User
from app.routers.payments import get_psp_adapter
from tests.factories import make_quote
from tests.helpers import auth_headers_for

AUTH = "/api/v1/payments/authorizations"


@pytest.fixture
def psp() -> SandboxPspAdapter:
    adapter = SandboxPspAdapter()
    app.dependency_overrides[get_psp_adapter] = lambda: adapter
    return adapter


def _daniel(db: Session) -> User:
    return db.scalars(select(User).where(User.email == "daniel@homedirect.test")).one()


def _payload(quote, token: str = "tok_test_approve", **kw):  # type: ignore[no-untyped-def]
    data = {
        "checkout_quote_id": str(quote.id), "payment_token": token,
        "amount_minor": quote.total_minor, "currency": quote.currency,
    }
    data.update(kw)
    return data


def _authorize(client, headers, quote, key="k-1", **kw):  # type: ignore[no-untyped-def]
    return client.post(AUTH, json=_payload(quote, **kw), headers={**headers, "Idempotency-Key": key})


def _system_headers(client: TestClient, db: Session) -> dict[str, str]:
    db.add(User(email="psp.system@homedirect.test", hashed_password=hash_password("Sys-pass-12345"), role="system",
                display_name="System", is_active=True))
    db.commit()
    token = client.post("/api/v1/auth/login", json={"email": "psp.system@homedirect.test", "password": "Sys-pass-12345"}).json()
    return {"Authorization": f"Bearer {token['access_token']}"}


def test_authorize_requires_key_and_customer(client, auth_headers, seeded, psp) -> None:  # type: ignore[no-untyped-def]
    quote = make_quote(seeded, customer=_daniel(seeded))
    seeded.commit()
    h = auth_headers("daniel@homedirect.test")
    assert client.post(AUTH, json=_payload(quote), headers=h).status_code == 400
    assert client.post(AUTH, json=_payload(quote)).status_code == 401
    crew = auth_headers("crew.lead@homedirect.test")
    assert _authorize(client, crew, quote).status_code == 403


def test_replay_and_key_reuse(client, auth_headers, seeded, psp) -> None:  # type: ignore[no-untyped-def]
    quote = make_quote(seeded, customer=_daniel(seeded))
    seeded.commit()
    h = auth_headers("daniel@homedirect.test")
    a = _authorize(client, h, quote)
    b = _authorize(client, h, quote)
    assert a.status_code == b.status_code == 201 and a.json() == b.json() and psp.authorize_calls == 1
    c = _authorize(client, h, quote, token="tok_test_decline")
    assert c.status_code == 409 and "IDEMPOTENCY_KEY_REUSED" in c.text


def test_declined_returns_409(client, auth_headers, seeded, psp) -> None:  # type: ignore[no-untyped-def]
    quote = make_quote(seeded, customer=_daniel(seeded))
    seeded.commit()
    r = _authorize(client, auth_headers("daniel@homedirect.test"), quote, token="tok_test_decline")
    assert r.status_code == 409 and "PAYMENT_AUTHORIZATION_FAILED" in r.text
    assert seeded.scalars(select(PaymentAttempt).where(PaymentAttempt.status == "authorization_failed")).one()


def test_timeout_503_then_reconcile(client, auth_headers, seeded, psp) -> None:  # type: ignore[no-untyped-def]
    quote = make_quote(seeded, customer=_daniel(seeded))
    seeded.commit()
    h = auth_headers("daniel@homedirect.test")
    r1 = _authorize(client, h, quote, token="tok_test_ambiguous")
    assert r1.status_code == 503 and "PARTNER_TIMEOUT" in r1.text
    r2 = _authorize(client, h, quote, token="tok_test_ambiguous")
    assert r2.status_code == 201 and r2.json()["status"] == "authorized"


def test_amount_mismatch_422(client, auth_headers, seeded, psp) -> None:  # type: ignore[no-untyped-def]
    quote = make_quote(seeded, customer=_daniel(seeded))
    seeded.commit()
    r = _authorize(client, auth_headers("daniel@homedirect.test"), quote, amount_minor=quote.total_minor + 1)
    assert r.status_code == 422
    fresh = select(PaymentAttempt).where(PaymentAttempt.provider_reference.not_like("PSP-HD-SAMPLE%"))
    assert seeded.scalars(fresh).first() is None


def test_response_and_request_carry_no_card_fields(client, auth_headers, seeded, psp) -> None:  # type: ignore[no-untyped-def]
    quote = make_quote(seeded, customer=_daniel(seeded))
    seeded.commit()
    h = auth_headers("daniel@homedirect.test")
    r = client.post(AUTH, json={**_payload(quote), "card_number": "4242424242424242"}, headers={**h, "Idempotency-Key": "k"})
    assert r.status_code == 422
    ok = _authorize(client, h, quote, key="k2")
    assert not {"card_number", "pan", "cvv", "expiry"} & set(ok.json())


def _authorized_payment(client, auth_headers, seeded, token="tok_test_approve"):  # type: ignore[no-untyped-def]
    quote = make_quote(seeded, customer=_daniel(seeded))
    seeded.commit()
    return _authorize(client, auth_headers("daniel@homedirect.test"), quote, token=token).json()["id"]


def test_manual_capture_forbidden_for_crew_and_customer(client, auth_headers, seeded, psp) -> None:  # type: ignore[no-untyped-def]
    pid = _authorized_payment(client, auth_headers, seeded)
    for email in ("crew.lead@homedirect.test", "daniel@homedirect.test"):
        assert client.post(f"/api/v1/payments/{pid}/capture", headers=auth_headers(email)).status_code == 403
    assert client.post(f"/api/v1/payments/{pid}/capture").status_code == 401


def test_system_capture_idempotent_and_gated(client, auth_headers, seeded, psp) -> None:  # type: ignore[no-untyped-def]
    pid = _authorized_payment(client, auth_headers, seeded)
    sys_h = _system_headers(client, seeded)
    wrong = "dispatch"  # default approved event is delivery
    assert client.post(f"/api/v1/payments/{pid}/capture", json={"event": wrong}, headers=sys_h).status_code == 409
    one = client.post(f"/api/v1/payments/{pid}/capture", headers=sys_h)
    two = client.post(f"/api/v1/payments/{pid}/capture", json={"event": "delivery"}, headers=sys_h)
    assert one.status_code == two.status_code == 200 and two.json()["status"] == "captured" and psp.capture_calls == 1


def test_capture_failure_state_over_http(client, auth_headers, seeded, psp) -> None:  # type: ignore[no-untyped-def]
    pid = _authorized_payment(client, auth_headers, seeded, "tok_test_capture_fail")
    r = client.post(f"/api/v1/payments/{pid}/capture", headers=_system_headers(client, seeded))
    assert r.status_code == 200 and r.json()["status"] == "capture_failed"


def test_unknown_payment_404(client, seeded, psp) -> None:  # type: ignore[no-untyped-def]
    h = _system_headers(client, seeded)
    assert client.post("/api/v1/payments/00000000-0000-0000-0000-000000000001/capture", headers=h).status_code == 404


def test_no_pan_fields_in_models_and_schemas() -> None:
    from app.schemas.payment import PaymentAuthorizationRequest, PaymentResponse

    banned = {"card_number", "pan", "cvv", "cvc", "expiry", "card"}
    assert not banned & set(PaymentAttempt.__table__.columns.keys())
    assert not banned & set(PaymentAuthorizationRequest.model_fields) and not banned & set(PaymentResponse.model_fields)
    _ = auth_headers_for  # imported for parity with other acceptance modules
