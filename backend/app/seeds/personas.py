"""Seed personas: the single source of truth for demo credentials (password = SEED_DEFAULT_PASSWORD)."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.security import hash_password
from app.core.timeutil import utcnow
from app.models.user import User

ORDER = 10

PERSONAS: list[dict[str, str | bool]] = [
    {"email": "daniel@homedirect.test", "display_name": "Daniel (P1)", "role": "customer", "consent": True},
    {"email": "lena@homedirect.test", "display_name": "Lena (P2)", "role": "customer", "consent": True},
    {"email": "sara.care@homedirect.test", "display_name": "Sara (P3)", "role": "care", "consent": False},
    {"email": "crew.lead@homedirect.test", "display_name": "Crew Lead (P7)", "role": "crew", "consent": False},
    {"email": "admin@homedirect.test", "display_name": "Admin", "role": "admin", "consent": False},
]


def seed(db: Session) -> None:
    password_hash: str | None = None
    for p in PERSONAS:
        if db.scalar(select(User).where(User.email == p["email"])):
            continue
        password_hash = password_hash or hash_password(get_settings().SEED_DEFAULT_PASSWORD)
        consent = bool(p["consent"])
        db.add(
            User(
                email=str(p["email"]), hashed_password=password_hash, role=str(p["role"]),
                display_name=str(p["display_name"]), is_active=True,
                consent_messages=consent, consent_marketing=False,
                consent_recorded_at=utcnow() if consent else None,
                consent_version="2026-01" if consent else None,
            )
        )
    db.flush()
