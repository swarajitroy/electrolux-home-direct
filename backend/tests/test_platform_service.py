from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.core.errors import AppError, ConflictError
from app.core.logging import mask_email, pii_masking_processor
from app.core.ratelimit import RateLimiter
from app.core.timeutil import utcnow
from app.models.platform import AuditLog
from app.models.platform import Session as UserSession
from app.models.user import User
from app.services.audit_service import AuditService
from app.services.auth_service import AuthService
from app.services.data_rights_service import DataRightsService
from app.services.idempotency_service import IdempotencyService
from tests.factories import make_user

CID = "corr-0000001"


def test_idempotency_replay_and_reuse(db_session: Session) -> None:
    svc = IdempotencyService(db_session)
    payload = {"a": 1, "b": 2}
    assert svc.lookup("1", "POST /orders", "k1", payload) is None
    svc.store("1", "POST /orders", "k1", payload, 201, {"id": "x"})
    assert svc.lookup("1", "POST /orders", "k1", {"b": 2, "a": 1}) == (201, {"id": "x"})
    with pytest.raises(ConflictError) as exc:
        svc.lookup("1", "POST /orders", "k1", {"a": 9})
    assert exc.value.code == "IDEMPOTENCY_KEY_REUSED" and exc.value.status_code == 409
    assert svc.lookup("2", "POST /orders", "k1", {"a": 9}) is None  # different actor


def test_idempotency_expired_record_ignored(db_session: Session) -> None:
    svc = IdempotencyService(db_session)
    row = svc.store("1", "e", "k", {}, 200, {})
    row.expires_at = utcnow() - timedelta(seconds=1)
    assert svc.lookup("1", "e", "k", {"different": True}) is None


def test_rate_limiter_window() -> None:
    now = [0.0]
    rl = RateLimiter(clock=lambda: now[0])
    assert [rl.hit("ip", 2, 60)[0] for _ in range(3)] == [True, True, False]
    now[0] = 61.0
    assert rl.hit("ip", 2, 60)[0] is True
    assert rl.hit("other", 2, 60)[0] is True


def test_session_inactivity_and_expiry(seeded: Session) -> None:
    auth = AuthService(seeded)
    token, session, _ = auth.login("daniel@homedirect.test", "HomeDirect!2026", CID)
    user, _s = auth.authenticate(token)
    assert user.email == "daniel@homedirect.test"
    session.last_activity_at = utcnow() - timedelta(minutes=31)
    seeded.commit()
    with pytest.raises(AppError) as exc:
        auth.authenticate(token)
    assert exc.value.status_code == 401
    assert seeded.get(UserSession, session.id).revoked_at is not None  # type: ignore[union-attr]

    token2, session2, _ = auth.login("daniel@homedirect.test", "HomeDirect!2026", CID)
    session2.expires_at = utcnow() - timedelta(seconds=1)
    seeded.commit()
    with pytest.raises(AppError):
        auth.authenticate(token2)


def test_session_stores_only_hashed_token(seeded: Session) -> None:
    token, session, _ = AuthService(seeded).login("daniel@homedirect.test", "HomeDirect!2026", CID)
    assert session.token_hash != token and len(session.token_hash) == 64


def test_audit_severity_and_failed_login_recorded(seeded: Session) -> None:
    with pytest.raises(AppError):
        AuthService(seeded).login("daniel@homedirect.test", "nope", CID)
    row = seeded.scalar(select(AuditLog).where(AuditLog.action == "auth.login", AuditLog.outcome == "failure"))
    assert row is not None and row.severity == "security" and row.correlation_id == CID
    with pytest.raises(AppError):
        AuditService(seeded).record(
            action="x", entity_type="t", entity_id="1", outcome="ok", correlation_id=CID, severity="bogus"
        )


def test_settings_reject_placeholders_in_production_only() -> None:
    Settings(ENVIRONMENT="development")
    Settings(ENVIRONMENT="local")
    with pytest.raises(ValueError):
        Settings(ENVIRONMENT="production", DEBUG=False)
    with pytest.raises(ValueError):
        Settings(BCRYPT_ROUNDS=4)
    good = "Zx9-real-looking-secret-value-4471-abcdef"
    Settings(
        ENVIRONMENT="production", DEBUG=False, JWT_SECRET_KEY=good, EVIDENCE_SIGNING_KEY=good + "1",
        PARTNER_CALLBACK_SECRET=good + "2", SEED_DEFAULT_PASSWORD=good + "3", CORS_ORIGINS="https://shop.test",
    )


def test_pii_masking() -> None:
    assert mask_email("daniel@homedirect.test") == "d***@homedirect.test"
    out = pii_masking_processor(None, "info", {"event": "x daniel@homedirect.test", "password": "p", "n": 1})
    assert out["password"] == "***" and "daniel@" not in out["event"]


def test_data_rights_due_date_and_anonymisation(seeded: Session) -> None:
    user = seeded.scalar(select(User).where(User.email == "lena@homedirect.test"))
    admin = seeded.scalar(select(User).where(User.role == "admin"))
    assert user and admin
    svc = DataRightsService(seeded)
    req = svc.submit(user, "deletion", CID)
    assert req.status == "submitted" and req.due_at > utcnow() + timedelta(days=29)
    svc.start(req.id, admin, CID)
    svc.complete(req.id, admin, CID)
    seeded.refresh(user)
    assert user.anonymised_at is not None and "lena" not in user.email and not user.is_active
    with pytest.raises(AppError):
        AuthService(seeded).login("lena@homedirect.test", "HomeDirect!2026", CID)
    assert svc.export_data(make_user(seeded).id)["orders"] == []
