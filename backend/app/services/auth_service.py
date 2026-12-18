"""Login, session validation (JWT + hashed-token session row + inactivity timeout), logout."""
from __future__ import annotations

import uuid
from datetime import timedelta

import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.errors import AuthenticationError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.core.timeutil import utcnow
from app.models.platform import Session as UserSession
from app.models.user import User
from app.services.audit_service import AuditService

_dummy_hash: list[str] = []


def _get_dummy_hash() -> str:
    """Verified against when the account does not exist, so timing does not reveal valid emails."""
    if not _dummy_hash:
        _dummy_hash.append(hash_password("not-a-real-password"))
    return _dummy_hash[0]


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.audit = AuditService(db)

    def login(self, email: str, password: str, correlation_id: str, ip: str | None = None) -> tuple[str, UserSession, User]:
        user = self.db.scalar(select(User).where(User.email == email.strip().lower()))
        ok = verify_password(password, user.hashed_password if user else _get_dummy_hash())
        if user is None or not ok or not user.is_active or user.anonymised_at is not None:
            self.audit.record(
                action="auth.login", entity_type="user", entity_id=user.id if user else "unknown",
                outcome="failure", severity="security", correlation_id=correlation_id,
                actor_id=str(user.id) if user else None, details={"ip": ip},
            )
            self.db.commit()
            raise AuthenticationError("UNAUTHENTICATED", "Invalid email or password")
        now = utcnow()
        session_id = uuid.uuid4()
        token, expires = create_access_token(user.id, user.role, session_id)
        session = UserSession(
            id=session_id, user_id=user.id, token_hash=hash_token(token), issued_at=now,
            expires_at=expires, last_activity_at=now,
        )
        self.db.add(session)
        self.audit.record(
            action="auth.login", entity_type="session", entity_id=session_id, outcome="success",
            correlation_id=correlation_id, actor=user, details={"ip": ip},
        )
        self.db.commit()
        return token, session, user

    def authenticate(self, token: str) -> tuple[User, UserSession]:
        try:
            claims = decode_access_token(token)
        except jwt.PyJWTError as exc:
            raise AuthenticationError("UNAUTHENTICATED", "Invalid or expired token") from exc
        session = self.db.scalar(select(UserSession).where(UserSession.token_hash == hash_token(token)))
        now = utcnow()
        if session is None or session.revoked_at is not None or session.expires_at <= now:
            raise AuthenticationError("UNAUTHENTICATED", "Session is no longer valid")
        idle = timedelta(minutes=get_settings().SESSION_INACTIVITY_MINUTES)
        if now - session.last_activity_at > idle:
            session.revoked_at = now
            self.db.commit()
            raise AuthenticationError("UNAUTHENTICATED", "Session expired due to inactivity")
        user = self.db.get(User, int(claims["sub"]))
        if user is None or not user.is_active or user.anonymised_at is not None:
            raise AuthenticationError("UNAUTHENTICATED", "Account is not active")
        session.last_activity_at = now
        self.db.commit()
        return user, session

    def logout(self, session: UserSession, user: User, correlation_id: str) -> None:
        session.revoked_at = utcnow()
        self.audit.record(
            action="auth.logout", entity_type="session", entity_id=session.id, outcome="success",
            correlation_id=correlation_id, actor=user,
        )
        self.db.commit()

    def revoke_all(self, user_id: int) -> None:
        now = utcnow()
        for s in self.db.scalars(select(UserSession).where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))):
            s.revoked_at = now
        self.db.flush()
