"""FR-008 service level: versioning, minimal payload, adapter accept/reject, order advance."""
from __future__ import annotations

import json
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters import PartnerTimeoutError
from app.adapters.stubs.tms_job_stub import TmsJobStub
from app.core.timeutil import utcnow
from app.models.commerce import CapacityWindow, DeliveryBooking, FitCheck
from app.models.fulfilment import JobSheetVersion
from app.models.platform import WorkItem
from app.services.fulfilment_service import FulfilmentService
from tests.factories import make_order, make_order_line, make_user


def _order(db: Session):  # type: ignore[no-untyped-def]
    customer = make_user(db, email="private.person@example.com", display_name="Private Person")
    order = make_order(db, customer, status="capacity_reserved")
    line = make_order_line(db, order, sku="FRIDGE-FF-600", category="fridge_freezer")
    window = CapacityWindow(
        postcode_zone="ZONE-HD1", size_class="large", starts_at=utcnow(), ends_at=utcnow(), remaining_capacity=3
    )
    db.add(window)
    db.flush()
    db.add(DeliveryBooking(order_id=order.id, window_id=window.id, status="committed", installation_requested=True,
                           haul_away_requested=True))
    db.flush()
    return order, line, customer


def _fit(db: Session, line: Any, customer: Any, **m: Any) -> FitCheck:
    row = FitCheck(
        order_line_id=line.id, sku=line.sku, customer_id=customer.id, method="manual", result="fits_with_kit",
        measurements_json={"cutout_width_mm": 600, "cutout_height_mm": 850, "cutout_depth_mm": 600,
                           "doorway_width_mm": 760, "has_stairs": False, **m},
    )
    db.add(row)
    db.flush()
    return row


def test_v1_created_then_unchanged_data_does_not_version(db_session: Session) -> None:
    order, line, customer = _order(db_session)
    _fit(db_session, line, customer)
    svc = FulfilmentService(db_session, TmsJobStub())
    v1 = svc.build_job_sheet(order.id, "c")
    assert v1.version == 1 and v1.status == "ready"
    assert svc.build_job_sheet(order.id, "c").id == v1.id
    assert db_session.scalars(select(WorkItem).where(WorkItem.work_type == "job_sheet_delivery")).all().__len__() == 1


def test_payload_content_and_minimisation(db_session: Session) -> None:
    order, line, customer = _order(db_session)
    _fit(db_session, line, customer)
    v1 = FulfilmentService(db_session, TmsJobStub()).build_job_sheet(order.id, "c")
    p = v1.payload_json
    assert p["order_reference"] == order.reference and p["job_type"] == "delivery"
    assert p["fit"]["result"] == "fits_with_kit" and p["fit"]["cutout_mm"] == {"width": 600, "height": 850, "depth": 600}
    assert p["access"]["doorway_width_mm"] == 760 and p["access"]["has_stairs"] is False
    assert p["services"] == {"installation": True, "haul_away": True}
    text = json.dumps(p).lower()
    for secret in ("private.person", "private person", "@", '"customer_id"', '"' + str(customer.id) + '"', "customer_id"):
        assert secret not in text


def test_changed_fit_appends_new_version(db_session: Session) -> None:
    order, line, customer = _order(db_session)
    fit = _fit(db_session, line, customer)
    svc = FulfilmentService(db_session, TmsJobStub())
    svc.build_job_sheet(order.id, "c")
    fit.measurements_json = {**fit.measurements_json, "doorway_width_mm": 700}
    v2 = svc.build_job_sheet(order.id, "c")
    assert v2.version == 2 and v2.payload_json["access"]["doorway_width_mm"] == 700
    versions = db_session.scalars(select(JobSheetVersion)).all()
    assert sorted(v.version for v in versions) == [1, 2]


def test_deliver_marks_sent_and_advances_order(db_session: Session) -> None:
    order, line, customer = _order(db_session)
    _fit(db_session, line, customer)
    tms = TmsJobStub()
    svc = FulfilmentService(db_session, tms)
    v1 = svc.build_job_sheet(order.id, "c")
    assert svc.deliver(v1.id, "c").status == "sent"
    assert order.status == "job_sheet_issued" and (order.reference, 1) in tms.received


def test_adapter_rejects_duplicate_and_malformed(db_session: Session) -> None:
    order, line, customer = _order(db_session)
    _fit(db_session, line, customer)
    tms = TmsJobStub()
    svc = FulfilmentService(db_session, tms)
    v1 = svc.build_job_sheet(order.id, "c")
    tms.received[(order.reference, 1)] = {}  # the partner already holds this version
    assert svc.deliver(v1.id, "c").status == "failed"
    assert order.status == "capacity_reserved"
    bad = JobSheetVersion(order_id=order.id, version=9, payload_json={"order_reference": order.reference}, status="ready")
    db_session.add(bad)
    db_session.flush()
    assert svc.deliver(bad.id, "c").status == "failed"


def test_partner_timeout_leaves_version_ready_for_retry(db_session: Session) -> None:
    order, line, customer = _order(db_session)
    _fit(db_session, line, customer)
    svc = FulfilmentService(db_session, TmsJobStub(mode="timeout"))
    v1 = svc.build_job_sheet(order.id, "c")
    with pytest.raises(PartnerTimeoutError):
        svc.deliver(v1.id, "c")
    assert v1.status == "ready"
