from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from app.adapters import PartnerTimeout
from app.adapters.stubs.asset_registration_stub import AssetRegistrationStub
from app.adapters.stubs.service_management_stub import ServiceManagementStub
from app.core.errors import PermissionDeniedError
from app.services.asset_service import AssetService
from tests.factories import make_asset, make_order, make_order_line, make_user


def _asset(db: Session, serial: str, status: str = "registration_pending"):  # type: ignore[no-untyped-def]
    cust = make_user(db)
    order = make_order(db, customer=cust)
    line = make_order_line(db, order)
    return cust, order, make_asset(db, line, cust, serial_number=serial, registration_status=status)


def test_register_success_and_idempotent(db_session: Session) -> None:
    _, _, a = _asset(db_session, "SAMPLE-SN-5001")
    svc = AssetService(db_session, AssetRegistrationStub())
    assert svc.register(a.id, "c").registration_status == "registered"
    assert svc.register(a.id, "c").registration_status == "registered"


def test_register_failure(db_session: Session) -> None:
    _, _, a = _asset(db_session, "SAMPLE-SN-5FAIL")
    assert AssetService(db_session, AssetRegistrationStub()).register(a.id, "c").registration_status == "registration_failed"


def test_register_timeout_propagates_state_unchanged(db_session: Session) -> None:
    _, _, a = _asset(db_session, "SAMPLE-SN-5TOUT")
    with pytest.raises(PartnerTimeout):
        AssetService(db_session, AssetRegistrationStub()).register(a.id, "c")
    assert a.registration_status == "registration_pending"


def test_read_customer_scope(db_session: Session) -> None:
    cust, order, _ = _asset(db_session, "SAMPLE-SN-5002")
    svc = AssetService(db_session, AssetRegistrationStub(), ServiceManagementStub())
    out = svc.read(order.id, cust, "c")
    assert out.asset.registration_source == "Home Direct order" and out.asset.order_reference == order.reference
    with pytest.raises(PermissionDeniedError):
        svc.read(order.id, make_user(db_session), "c")
