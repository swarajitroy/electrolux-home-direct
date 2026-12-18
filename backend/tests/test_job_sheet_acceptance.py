"""FR-008 acceptance: read endpoint roles, worker delivery, seeded sample sheets."""
from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.commerce import FitCheck, Order
from app.models.fulfilment import JobSheetVersion
from app.models.platform import OutboxEvent
from app.models.user import User
from app.routers.job_sheets import _tms_job
from app.seeds import job_sheets as seeder
from app.services.fulfilment_service import FulfilmentService
from app.workers.runner import run_once
from tests.factories import make_order, make_order_line

EMAILS = {"daniel": "daniel@homedirect.test", "lena": "lena@homedirect.test"}


def _user(db: Session, email: str) -> User:
    u = db.scalar(select(User).where(User.email == email))
    assert u is not None
    return u


def _order_with_fit(db: Session, email: str = EMAILS["daniel"]):  # type: ignore[no-untyped-def]
    owner = _user(db, email)
    order = make_order(db, owner, reference="HD-SAMPLE-FIT-T")
    line = make_order_line(db, order, sku="FRIDGE-FF-600", category="fridge_freezer")
    db.add(FitCheck(order_line_id=line.id, sku=line.sku, customer_id=owner.id, method="manual", result="fits_with_kit",
                    measurements_json={"cutout_width_mm": 600, "cutout_height_mm": 850, "cutout_depth_mm": 600,
                                       "doorway_width_mm": 760, "has_stairs": False}))
    db.commit()
    return order, line


def test_worker_builds_and_sends_job_sheet_on_request(client: TestClient, auth_headers, seeded: Session) -> None:  # type: ignore[no-untyped-def]
    _tms_job.received.clear()
    order, line = _order_with_fit(seeded)
    FulfilmentService(seeded).request_job_sheet(order.id, "corr")
    seeded.commit()
    run_once(seeded)  # event -> version + work item
    run_once(seeded)  # work item -> sent
    seeded.refresh(order)
    assert order.status == "job_sheet_issued"
    r = client.get(f"/api/v1/orders/{order.id}/job-sheet", headers=auth_headers("crew.lead@homedirect.test"))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["current_version"] == 1 and body["current_status"] == "sent"
    assert body["order_line_ids"] == [str(line.id)]
    assert body["versions"][0]["payload"]["fit"]["result"] == "fits_with_kit"
    assert seeded.scalars(select(OutboxEvent).where(OutboxEvent.event_type == "job_sheet.requested")).first() is not None


def test_roles_on_read(client: TestClient, auth_headers, seeded: Session) -> None:  # type: ignore[no-untyped-def]
    order, _line = _order_with_fit(seeded)
    FulfilmentService(seeded).build_job_sheet(order.id, "c")
    seeded.commit()
    url = f"/api/v1/orders/{order.id}/job-sheet"
    assert client.get(url).status_code == 401
    assert client.get(url, headers=auth_headers("sara.care@homedirect.test")).json()["versions"][0]["payload"] is not None
    owner = client.get(url, headers=auth_headers(EMAILS["daniel"])).json()
    assert owner["versions"][0]["status"] == "ready" and owner["versions"][0]["payload"] is None and owner["history"] == []
    assert client.get(url, headers=auth_headers(EMAILS["lena"])).status_code == 403
    missing = "/api/v1/orders/00000000-0000-0000-0000-000000000009/job-sheet"
    assert client.get(missing, headers=auth_headers("admin@homedirect.test")).status_code == 404


def test_history_lists_changed_fields(client: TestClient, auth_headers, seeded: Session) -> None:  # type: ignore[no-untyped-def]
    order, _line = _order_with_fit(seeded)
    svc = FulfilmentService(seeded)
    svc.build_job_sheet(order.id, "c")
    fit = seeded.scalars(select(FitCheck)).one()
    fit.measurements_json = {**fit.measurements_json, "has_stairs": True}
    svc.build_job_sheet(order.id, "c")
    seeded.commit()
    body = client.get(f"/api/v1/orders/{order.id}/job-sheet", headers=auth_headers("crew.lead@homedirect.test")).json()
    assert [h["version"] for h in body["history"]] == [1, 2]
    assert body["history"][1]["changed_fields"] == ["access"]


def test_seeder_writes_v1_v2_once(seeded: Session) -> None:
    order = seeded.scalars(select(Order).where(Order.reference == seeder.ORDER_REFERENCE)).one()
    seeder.seed(seeded)
    seeder.seed(seeded)
    versions = seeded.scalars(select(JobSheetVersion).where(JobSheetVersion.order_id == order.id)).all()
    assert sorted(v.version for v in versions) == [1, 2]
    v2 = next(v for v in versions if v.version == 2).payload_json
    assert v2["fit"] == {"result": "fits_with_kit", "cutout_mm": {"width": 600, "height": 850, "depth": 600}}
    assert v2["access"]["doorway_width_mm"] == 760 and v2["access"]["has_stairs"] is False
