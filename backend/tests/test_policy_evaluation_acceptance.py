# ruff: noqa: E501
from __future__ import annotations

from collections.abc import Callable

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.fulfilment import PostPurchaseCase
from app.schemas.policy import PolicyDecisionResponse

Headers = Callable[[str], dict[str, str]]
CARE = "sara.care@homedirect.test"
FORBIDDEN_FIELDS = {"remedy", "refund", "schedule", "scheduling", "confirm", "confirmation", "execute", "slot", "action"}


def _eval(client: TestClient, db: Session, ref: str, channel: str, headers: dict[str, str]) -> dict[str, object]:
    cid = db.scalars(select(PostPurchaseCase).where(PostPurchaseCase.reference == ref)).one().id
    r = client.post(f"/api/v1/damage-cases/{cid}/evaluations", json={"channel": channel}, headers=headers)
    assert r.status_code == 201, r.text
    body: dict[str, object] = r.json()
    return body


def test_execution_available_always_false_and_no_execution_fields(client: TestClient, seeded: Session, auth_headers: Headers) -> None:
    for ref in ("HD-CASE-SEED0001", "HD-CASE-SEED0003"):
        body = _eval(client, seeded, ref, "care", auth_headers(CARE))
        assert body["execution_available"] is False
        assert not (set(body) & FORBIDDEN_FIELDS)
    assert not (set(PolicyDecisionResponse.model_fields) & FORBIDDEN_FIELDS)
    assert PolicyDecisionResponse.model_json_schema()["properties"]["execution_available"].get("const") is False


def test_web_and_care_give_the_same_outcome(client: TestClient, seeded: Session, auth_headers: Headers) -> None:
    web = _eval(client, seeded, "HD-CASE-SEED0001", "web", auth_headers("daniel@homedirect.test"))
    care = _eval(client, seeded, "HD-CASE-SEED0001", "care", auth_headers(CARE))
    assert (web["outcome"], web["fee_minor"], web["rule_version_id"]) == (care["outcome"], care["fee_minor"], care["rule_version_id"])
    assert web["input_hash"] != care["input_hash"]  # channel is part of the canonical record


def test_hd_sample_orders_eligible_vs_ineligible(client: TestClient, seeded: Session, auth_headers: Headers) -> None:
    assert _eval(client, seeded, "HD-CASE-SEED0001", "care", auth_headers(CARE))["outcome"] == "remedy_eligible"
    assert _eval(client, seeded, "HD-CASE-SEED0003", "care", auth_headers(CARE))["outcome"] == "ineligible"
