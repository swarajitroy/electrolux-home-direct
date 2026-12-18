"""Password hashing (bcrypt) and JWT helpers (PyJWT). Tokens always carry `exp`."""
from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timedelta
from typing import Any

import bcrypt
import jwt

from app.config import get_settings
from app.core.timeutil import utcnow


def hash_password(password: str) -> str:
    rounds = get_settings().BCRYPT_ROUNDS
    return bcrypt.hashpw(password.encode()[:72], bcrypt.gensalt(rounds=rounds)).decode()


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode()[:72], hashed.encode())
    except ValueError:
        return False


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_access_token(user_id: int, role: str, session_id: uuid.UUID) -> tuple[str, datetime]:
    settings = get_settings()
    now = utcnow()
    expires = now + timedelta(minutes=settings.JWT_EXPIRE_MINUTES)
    payload = {"sub": str(user_id), "role": role, "sid": str(session_id), "iat": now, "exp": expires}
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM), expires


def decode_access_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    return jwt.decode(
        token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM], options={"require": ["exp", "sub", "sid"]}
    )
