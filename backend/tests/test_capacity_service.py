from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy.orm import Session

from app.adapters.stubs.tms_capacity_stub import TmsCapacityStub
from app.core.errors import AppError
from app.core.timeutil import utcnow
from app.models.commerce import CapacityWindow
from app.schemas.capacity import CapacityQuery
from app.services.capacity_service import NO_WINDOW_MESSAGE, CapacityService
from app.services.policy_configuration_service import ApprovedConfigurationService
from tests.factories import make_window

Q = {"postcode": "HD1 1AA", "size_class": "large"}


def test_earliest_first_and_excludes_zero_capacity(seeded: Session) -> None:
    svc = CapacityService(seeded, TmsCapacityStub())
    earliest = svc.query_windows(CapacityQuery(**Q), "c1").windows
    assert [w.starts_at for w in earliest] == sorted(w.starts_at for w in earliest)
    assert len(earliest) == 3
    first = seeded.get(CapacityWindow, earliest[0].id)
    assert first is not None
    first.remaining_capacity = 0
    seeded.commit()
    assert len(svc.query_windows(CapacityQuery(**Q), "c1").windows) == 2


def test_no_capacity_for_size_class(seeded: Session) -> None:
    query = CapacityQuery(postcode="HD1 1AA", size_class="built_under")
    res = CapacityService(seeded, TmsCapacityStub()).query_windows(query, "c")
    assert res.windows == []
    assert res.message == NO_WINDOW_MESSAGE


def test_unknown_postcode_has_no_windows(seeded: Session) -> None:
    res = CapacityService(seeded, TmsCapacityStub()).query_windows(CapacityQuery(postcode="ZZ9 9ZZ", size_class="large"), "c")
    assert res.windows == []


def test_past_windows_excluded(db_session: Session) -> None:
    make_window(db_session, postcode_zone="ZONE-HD1", size_class="x", starts_at=utcnow() - timedelta(hours=3),
                ends_at=utcnow() - timedelta(hours=1), remaining_capacity=3)
    db_session.commit()
    res = CapacityService(db_session, TmsCapacityStub()).query_windows(CapacityQuery(postcode="HD1 1AA", size_class="x"), "c")
    assert res.windows == []


@pytest.mark.parametrize("mode", ["timeout", "malformed"])
def test_partner_failure_is_partner_timeout(db_session: Session, mode: str) -> None:
    tms = TmsCapacityStub(mode=mode)  # type: ignore[arg-type]
    with pytest.raises(AppError) as exc:
        CapacityService(db_session, tms).query_windows(CapacityQuery(**Q), "c")
    assert exc.value.code == "PARTNER_TIMEOUT"
    assert exc.value.status_code == 503
    assert tms.calls == (2 if mode == "timeout" else 1)  # one retry on timeout only


def test_preflight_passes_when_seeded_and_fails_when_key_missing(seeded: Session) -> None:
    from app.config import get_settings
    from app.models.policy import ApprovedPolicyConfiguration

    svc = ApprovedConfigurationService(seeded)
    market = get_settings().MARKET
    assert svc.preflight_problems(market) == []
    row = svc.active(market, "capture_event")
    assert isinstance(row, ApprovedPolicyConfiguration)
    row.active = False
    seeded.flush()
    assert any("capture_event" in p for p in svc.preflight_problems(market))
    with pytest.raises(AppError):
        svc.assert_activatable(market)
