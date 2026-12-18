# ruff: noqa: E501
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.stubs.service_management_stub import ServiceManagementStub
from app.main import app
from app.models.commerce import Order
from app.routers.assets import get_service_management_adapter


def _order(db: Session, ref: str) -> Order:
    return db.scalars(select(Order).where(Order.reference == ref)).one()


def test_seeded_registered_asset_for_owner_care_crew(client, seeded: Session, auth_headers) -> None:  # type: ignore[no-untyped-def]
    o = _order(seeded, "HD-SAMPLE-0002")
    for email in ("daniel@homedirect.test", "sara.care@homedirect.test", "crew.lead@homedirect.test"):
        r = client.get(f"/api/v1/orders/{o.id}/asset", headers=auth_headers(email))
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["asset"]["serial_number"] == "SAMPLE-SN-4402"
        assert body["asset"]["registration_status"] == "registered"
        assert body["asset"]["registration_source"] == "Home Direct order"
        assert body["service_reference"]["status"] == "found"


def test_pending_asset_and_missing_asset(client, seeded: Session, auth_headers) -> None:  # type: ignore[no-untyped-def]
    h = auth_headers("sara.care@homedirect.test")
    o4 = _order(seeded, "HD-SAMPLE-0004")
    r = client.get(f"/api/v1/orders/{o4.id}/asset", headers=h)
    assert r.json()["asset"]["registration_status"] == "registration_pending"
    assert r.json()["service_reference"]["status"] == "absent"
    assert client.get(f"/api/v1/orders/{_order(seeded, 'HD-SAMPLE-0005').id}/asset", headers=h).status_code == 404


def test_unavailable_returns_200(client, seeded: Session, auth_headers) -> None:  # type: ignore[no-untyped-def]
    app.dependency_overrides[get_service_management_adapter] = lambda: ServiceManagementStub("timeout")
    o = _order(seeded, "HD-SAMPLE-0002")
    r = client.get(f"/api/v1/orders/{o.id}/asset", headers=auth_headers("daniel@homedirect.test"))
    assert r.status_code == 200
    assert r.json()["service_reference"] == {"status": "unavailable", "code": "SERVICE_MANAGEMENT_UNAVAILABLE"}


def test_other_customer_forbidden_and_anonymous(client, seeded: Session, auth_headers) -> None:  # type: ignore[no-untyped-def]
    from app.core.security import hash_password
    from app.models.user import User

    seeded.add(User(email="other@x.test", hashed_password=hash_password("Pw-other-12345"), role="customer", display_name="O", is_active=True))
    seeded.commit()
    o = _order(seeded, "HD-SAMPLE-0002")
    from tests.helpers import login

    tok = login(client, "other@x.test", "Pw-other-12345")["access_token"]
    assert client.get(f"/api/v1/orders/{o.id}/asset", headers={"Authorization": f"Bearer {tok}"}).status_code == 403
    assert client.get(f"/api/v1/orders/{o.id}/asset").status_code == 401


def test_seeder_idempotent(seeded: Session) -> None:
    from app.models.fulfilment import Asset
    from app.seeds import assets

    n = len(seeded.scalars(select(Asset)).all())
    assets.seed(seeded)
    assert len(seeded.scalars(select(Asset)).all()) == n == 2
