from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from app.adapters.stubs.service_management_stub import ServiceManagementStub
from app.models.fulfilment import Asset
from app.services.asset_service import AssetService
from tests.factories import make_asset, make_order, make_order_line, make_user


@pytest.mark.parametrize(
    ("mode", "status", "code", "calls"),
    [
        ("found", "found", "SERVICE_REFERENCE_FOUND", 1),
        ("absent", "absent", "SERVICE_REFERENCE_ABSENT", 1),
        ("timeout", "unavailable", "SERVICE_MANAGEMENT_UNAVAILABLE", 2),
        ("unavailable", "unavailable", "SERVICE_MANAGEMENT_UNAVAILABLE", 2),
        ("rejected", "unavailable", "SERVICE_MANAGEMENT_UNAVAILABLE", 1),
        ("protocol_error", "unavailable", "SERVICE_MANAGEMENT_UNAVAILABLE", 1),
    ],
)
def test_modes_retry_and_state_unchanged(db_session: Session, mode: str, status: str, code: str, calls: int) -> None:
    cust = make_user(db_session)
    order = make_order(db_session, customer=cust)
    asset = make_asset(db_session, make_order_line(db_session, order), cust, serial_number="SAMPLE-SN-6001")
    db_session.commit()
    before = (asset.registration_status, order.status, db_session.query(Asset).count())
    stub = ServiceManagementStub(mode)
    ref = AssetService(db_session, service_mgmt=stub).service_reference(order.reference, "c")
    assert (ref.status, ref.code, stub.calls) == (status, code, calls)
    assert not db_session.dirty and not db_session.new
    assert before == (asset.registration_status, order.status, db_session.query(Asset).count())


def test_fixture_marker_by_reference() -> None:
    assert ServiceManagementStub()._mode_for("HD-X-SMTIMEOUT") == "timeout"
    assert ServiceManagementStub()._mode_for("HD-SAMPLE-0002") == "found"
