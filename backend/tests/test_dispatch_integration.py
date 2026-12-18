# ruff: noqa: E501
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.fulfilment import Asset
from tests.factories import make_order, make_order_line


def test_work_handler_registers_asset(client, seeded: Session, auth_headers) -> None:  # type: ignore[no-untyped-def]
    from app.models.platform import WorkItem
    from app.workers import registry

    order = make_order(seeded, status="job_sheet_issued")
    make_order_line(seeded, order)
    seeded.commit()
    h = auth_headers("crew.lead@homedirect.test")
    r = client.post(f"/api/v1/orders/{order.id}/dispatch-scans", json={"serial_number": "SAMPLE-SN-7001"}, headers=h)
    assert r.status_code == 201, r.text
    item = seeded.scalars(select(WorkItem).where(WorkItem.work_type == "asset_registration")).one()
    handler = registry.work_handler("asset_registration")
    assert handler is not None
    handler(seeded, item)
    assert seeded.scalars(select(Asset).where(Asset.serial_number == "SAMPLE-SN-7001")).one().registration_status == "registered"


def test_registration_failure_marks_failed_and_alerts(client, seeded: Session, auth_headers) -> None:  # type: ignore[no-untyped-def]
    from app.models.platform import AuditLog, WorkItem
    from app.workers import registry

    order = make_order(seeded, status="job_sheet_issued")
    make_order_line(seeded, order)
    seeded.commit()
    h = auth_headers("crew.lead@homedirect.test")
    assert client.post(f"/api/v1/orders/{order.id}/dispatch-scans", json={"serial_number": "SAMPLE-SN-7FAIL"}, headers=h).status_code == 201
    item = seeded.scalars(select(WorkItem).where(WorkItem.work_type == "asset_registration")).one()
    handler = registry.work_handler("asset_registration")
    assert handler is not None
    handler(seeded, item)
    assert seeded.scalars(select(Asset).where(Asset.serial_number == "SAMPLE-SN-7FAIL")).one().registration_status == "registration_failed"
    assert seeded.scalars(select(AuditLog).where(AuditLog.severity == "critical", AuditLog.action == "asset.registration_failed")).first()
