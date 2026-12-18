# ruff: noqa: E501
from __future__ import annotations

from collections.abc import Callable

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.fulfilment import PostPurchaseCase
from app.models.policy import PolicyDecision

Headers = Callable[[str], dict[str, str]]
DANIEL, CARE, CREW = "daniel@homedirect.test", "sara.care@homedirect.test", "crew.lead@homedirect.test"


def _case_id(db: Session, ref: str) -> str:
    return str(db.scalars(select(PostPurchaseCase).where(PostPurchaseCase.reference == ref)).one().id)


def test_customer_owner_evaluates_seed_case(client: TestClient, seeded: Session, auth_headers: Headers) -> None:
    cid = _case_id(seeded, "HD-CASE-SEED0001")
    r = client.post(f"/api/v1/damage-cases/{cid}/evaluations", json={"channel": "web"}, headers=auth_headers(DANIEL))
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["outcome"] == "remedy_eligible" and body["execution_available"] is False and body["case_status"] == "evaluated"


def test_seed_case_0003_is_ineligible(client: TestClient, seeded: Session, auth_headers: Headers) -> None:
    r = client.post(f"/api/v1/damage-cases/{_case_id(seeded, 'HD-CASE-SEED0003')}/evaluations", json={"channel": "care"}, headers=auth_headers(CARE))
    assert r.status_code == 201 and r.json()["outcome"] == "ineligible"
    assert len(seeded.scalars(select(PolicyDecision)).all()) == 1


def test_roles_and_validation(client: TestClient, seeded: Session, auth_headers: Headers) -> None:
    url = f"/api/v1/damage-cases/{_case_id(seeded, 'HD-CASE-SEED0001')}/evaluations"
    assert client.post(url, json={"channel": "web"}).status_code == 401
    assert client.post(url, json={"channel": "web"}, headers=auth_headers(CREW)).status_code == 403
    assert client.post(url, json={"channel": "ai"}, headers=auth_headers(CARE)).status_code == 422
    assert client.post(url, json={"channel": "web", "remedy": "refund"}, headers=auth_headers(CARE)).status_code == 422


def test_precondition_409_over_http(client: TestClient, seeded: Session, auth_headers: Headers) -> None:
    from tests.factories import make_case, make_order, make_order_line

    case = make_case(seeded, make_order_line(seeded, make_order(seeded, status="dispatched")))
    seeded.commit()
    r = client.post(f"/api/v1/damage-cases/{case.id}/evaluations", json={"channel": "care"}, headers=auth_headers(CARE))
    assert r.status_code == 409
    assert "POLICY_PRECONDITION_FAILED" in str(r.json()["detail"])
