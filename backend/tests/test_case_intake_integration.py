from __future__ import annotations

from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.adapters.stubs.evidence_storage_stub import LocalEvidenceStorage
from app.models.fulfilment import CaseEvidence, PostPurchaseCase
from app.models.platform import IdempotencyRecord
from app.models.user import User
from app.seed import seed_database
from tests.factories import make_order, make_order_line


def test_idempotency_record_and_evidence_rows(db_session: Session, seeded: Session, tmp_path: Path) -> None:
    from app.adapters.stubs.pim_stub import PimStub
    from app.schemas.damage_case import DamageCaseRequest
    from app.services.case_intake_service import CaseIntakeService

    daniel = seeded.scalar(select(User).where(User.email == "daniel@homedirect.test"))
    assert daniel is not None
    line = make_order_line(seeded, make_order(seeded, daniel))
    store = LocalEvidenceStorage(tmp_path)
    refs = [store.put(b"a", "image/jpeg", daniel.id, "h").reference, store.put(b"b", "image/png", daniel.id, "h").reference]
    svc = CaseIntakeService(seeded, store, PimStub())
    body = DamageCaseRequest(order_line_id=line.id, photo_references=refs)
    first = svc.submit(body, daniel, "same", "c")[1]
    second = svc.submit(body, daniel, "same", "c")[1]
    assert first.id == second.id
    assert seeded.scalar(select(func.count()).select_from(PostPurchaseCase)) == 3  # plus the two seeded sample cases
    assert seeded.scalar(select(func.count()).select_from(CaseEvidence)) == 2
    assert seeded.scalar(select(func.count()).select_from(IdempotencyRecord)) == 1


def test_case_seeder_is_idempotent(db_session: Session) -> None:
    seed_database(db_session)
    seed_database(db_session)
    assert db_session.scalar(select(func.count()).select_from(PostPurchaseCase)) == 2  # cases on HD-SAMPLE-0002 and 0003
    from app.seeds.cases import seed

    seed(db_session)
    seed(db_session)
    assert db_session.scalar(select(func.count()).select_from(PostPurchaseCase)) == 2
