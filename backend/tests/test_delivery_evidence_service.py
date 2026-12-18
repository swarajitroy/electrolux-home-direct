# ruff: noqa: E501
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.stubs.evidence_storage_stub import LocalEvidenceStorage
from app.adapters.stubs.sandbox_psp import SandboxPspAdapter
from app.config import reset_settings_cache
from app.core.errors import ConflictError
from app.models.fulfilment import FulfilmentEvidence
from app.models.platform import AuditLog, OutboxEvent, WorkItem
from app.models.user import User
from app.schemas.delivery_evidence import DeliveryEvidenceRequest
from app.services.evidence_recording_service import EvidenceRecordingService
from tests.factories import make_order, make_order_line, make_payment


def _storage(tmp_path: Path) -> LocalEvidenceStorage:
    return LocalEvidenceStorage(tmp_path)


def _put(storage: LocalEvidenceStorage, n: int = 1) -> list[str]:
    return [storage.put(b"x" * (i + 1), "image/jpeg", 1, f"{i:064d}").reference for i in range(n)]


def _service(db: Session, storage: LocalEvidenceStorage) -> EvidenceRecordingService:
    return EvidenceRecordingService(db, storage, SandboxPspAdapter())


def _crew(seeded: Session) -> User:
    return seeded.scalars(select(User).where(User.role == "crew")).first()  # type: ignore[return-value]


def _missing(exc: HTTPException) -> list[str]:
    detail = exc.detail
    assert isinstance(detail, dict) and detail["code"] == "EVIDENCE_INCOMPLETE"
    return list(detail["missing"])


@pytest.mark.parametrize(
    ("photos", "signature", "haul", "reason", "expected"),
    [
        (0, True, "collected", None, ["photos"]),
        (1, False, "collected", None, ["signature"]),
        (1, True, None, None, ["haul_away_status"]),
        (1, True, "exceptioned", None, ["haul_away_reason"]),
        (1, True, "exceptioned", "  ", ["haul_away_reason"]),
        (0, False, None, None, ["photos", "signature", "haul_away_status"]),
    ],
)
def test_incomplete_matrix_changes_nothing(
    seeded: Session, tmp_path: Path, photos: int, signature: bool, haul: str | None, reason: str | None, expected: list[str]
) -> None:
    st = _storage(tmp_path)
    order = make_order(seeded, status="dispatched")
    make_order_line(seeded, order)
    seeded.commit()
    refs = _put(st, photos + 1)
    req = DeliveryEvidenceRequest(
        photo_references=refs[1:], signature_reference=refs[0] if signature else None,
        haul_away_status=haul, haul_away_reason=reason,  # type: ignore[arg-type]
    )
    with pytest.raises(HTTPException) as err:
        _service(seeded, st).record(order.id, req, _crew(seeded), "c1")
    assert err.value.status_code == 409 and _missing(err.value) == expected
    seeded.refresh(order)
    assert order.status == "dispatched"
    assert seeded.scalars(select(FulfilmentEvidence).where(FulfilmentEvidence.order_id == order.id)).first() is None
    assert seeded.scalars(select(OutboxEvent).where(OutboxEvent.event_type == "delivery.evidence_recorded")).first() is None


def test_unknown_photo_reference_counts_as_missing(seeded: Session, tmp_path: Path) -> None:
    st = _storage(tmp_path)
    order = make_order(seeded, status="dispatched")
    seeded.commit()
    sig = _put(st)[0]
    req = DeliveryEvidenceRequest(photo_references=["ev-" + "9" * 32], signature_reference=sig, haul_away_status="collected")
    with pytest.raises(HTTPException) as err:
        _service(seeded, st).record(order.id, req, _crew(seeded), "c1")
    assert _missing(err.value) == ["photos"]


def test_complete_evidence_delivers_and_publishes(seeded: Session, tmp_path: Path) -> None:
    st = _storage(tmp_path)
    order = make_order(seeded, status="dispatched")
    make_order_line(seeded, order)
    seeded.commit()
    refs = _put(st, 3)
    req = DeliveryEvidenceRequest(photo_references=refs[:2], signature_reference=refs[2], haul_away_status="collected")
    out = _service(seeded, st).record(order.id, req, _crew(seeded), "c1")
    assert out.order_status == "delivered" and out.photo_count == 2 and not out.idempotent_replay
    assert seeded.scalars(select(OutboxEvent).where(OutboxEvent.event_type == "delivery.evidence_recorded")).one()
    assert seeded.scalars(select(WorkItem).where(WorkItem.work_type == "evidence_processing")).one()
    assert seeded.scalars(select(AuditLog).where(AuditLog.action == "delivery.evidence_recorded")).one()


def test_double_submit_is_idempotent(seeded: Session, tmp_path: Path) -> None:
    st = _storage(tmp_path)
    order = make_order(seeded, status="dispatched")
    seeded.commit()
    refs = _put(st, 2)
    req = DeliveryEvidenceRequest(photo_references=refs[:1], signature_reference=refs[1], haul_away_status="declined")
    svc = _service(seeded, st)
    first = svc.record(order.id, req, _crew(seeded), "c1")
    second = svc.record(order.id, req, _crew(seeded), "c2")
    assert second.idempotent_replay and second.evidence_id == first.evidence_id
    assert len(seeded.scalars(select(FulfilmentEvidence).where(FulfilmentEvidence.order_id == order.id)).all()) == 1
    assert len(seeded.scalars(select(OutboxEvent).where(OutboxEvent.event_type == "delivery.evidence_recorded")).all()) == 1


def test_not_dispatched_conflicts(seeded: Session, tmp_path: Path) -> None:
    st = _storage(tmp_path)
    order = make_order(seeded, status="job_sheet_issued")
    seeded.commit()
    refs = _put(st, 2)
    req = DeliveryEvidenceRequest(photo_references=refs[:1], signature_reference=refs[1], haul_away_status="collected")
    with pytest.raises(ConflictError):
        _service(seeded, st).record(order.id, req, _crew(seeded), "c1")


def test_exception_with_reason_raises_delivery_exception(seeded: Session, tmp_path: Path) -> None:
    st = _storage(tmp_path)
    order = make_order(seeded, status="dispatched")
    seeded.commit()
    refs = _put(st, 2)
    req = DeliveryEvidenceRequest(
        photo_references=refs[:1], signature_reference=refs[1], haul_away_status="exceptioned", haul_away_reason="Old unit blocked"
    )
    out = _service(seeded, st).record(order.id, req, _crew(seeded), "c1")
    assert out.delivery_exception
    event = seeded.scalars(select(OutboxEvent).where(OutboxEvent.event_type == "delivery_exception")).one()
    assert event.payload_json["correction_path"] == "care_review"


@pytest.mark.parametrize(("configured", "expect_capture"), [("delivery", True), ("dispatch", False)])
def test_capture_only_when_delivery_is_the_approved_event(
    seeded: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, configured: str, expect_capture: bool
) -> None:
    monkeypatch.setenv("CAPTURE_EVENT", configured)
    reset_settings_cache()
    try:
        st = _storage(tmp_path)
        order = make_order(seeded, status="dispatched")
        pay = make_payment(seeded, order)
        seeded.commit()
        refs = _put(st, 2)
        req = DeliveryEvidenceRequest(photo_references=refs[:1], signature_reference=refs[1], haul_away_status="collected")
        out = _service(seeded, st).record(order.id, req, _crew(seeded), "c1")
        seeded.refresh(pay)
        assert out.capture_requested is expect_capture
        assert (pay.status == "capture_pending") is expect_capture
    finally:
        monkeypatch.delenv("CAPTURE_EVENT")
        reset_settings_cache()
