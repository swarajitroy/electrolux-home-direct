# ruff: noqa: E501
from __future__ import annotations

from sqlalchemy.orm import Session

from tests.factories import make_order, make_order_line

URL = "/api/v1/orders/{}/dispatch-scans"


def _job_order(db: Session):  # type: ignore[no-untyped-def]
    order = make_order(db, status="job_sheet_issued")
    make_order_line(db, order)
    db.commit()
    return order


def test_crew_scan_ok_and_response_shape(client, seeded: Session, auth_headers) -> None:  # type: ignore[no-untyped-def]
    order = _job_order(seeded)
    r = client.post(URL.format(order.id), json={"serial_number": "SAMPLE-SN-8001"}, headers=auth_headers("crew.lead@homedirect.test"))
    assert r.status_code == 201
    assert r.json()["asset_registration_status"] == "registration_pending"
    assert r.json()["order_status"] == "dispatched"


def test_seed_order_expected_serial(client, seeded: Session, auth_headers) -> None:  # type: ignore[no-untyped-def]
    from sqlalchemy import select

    from app.models.commerce import Order

    o = seeded.scalars(select(Order).where(Order.reference == "HD-SAMPLE-0001")).one()
    h = auth_headers("crew.lead@homedirect.test")
    assert client.post(URL.format(o.id), json={"serial_number": "SAMPLE-SN-4402"}, headers=h).json() == {"detail": "SERIAL_MISMATCH"}
    assert client.post(URL.format(o.id), json={"serial_number": "SAMPLE-SN-4471"}, headers=h).status_code == 201


def test_non_crew_forbidden(client, seeded: Session, auth_headers) -> None:  # type: ignore[no-untyped-def]
    order = _job_order(seeded)
    for email in ("daniel@homedirect.test", "sara.care@homedirect.test"):
        r = client.post(URL.format(order.id), json={"serial_number": "SAMPLE-SN-8002"}, headers=auth_headers(email))
        assert r.status_code == 403
    assert client.post(URL.format(order.id), json={"serial_number": "SAMPLE-SN-8002"}).status_code == 401


def test_unknown_order_404_and_bad_serial_422(client, seeded: Session, auth_headers) -> None:  # type: ignore[no-untyped-def]
    import uuid

    h = auth_headers("crew.lead@homedirect.test")
    assert client.post(URL.format(uuid.uuid4()), json={"serial_number": "SAMPLE-SN-8003"}, headers=h).status_code == 404
    order = _job_order(seeded)
    assert client.post(URL.format(order.id), json={"serial_number": "nope"}, headers=h).status_code == 422
