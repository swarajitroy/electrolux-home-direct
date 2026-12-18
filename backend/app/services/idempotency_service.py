"""Idempotency keyed by actor + endpoint + key, with a SHA-256 request hash."""
from __future__ import annotations

import hashlib
import json
from datetime import timedelta
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.errors import ConflictError
from app.core.timeutil import utcnow
from app.models.platform import IdempotencyRecord


def request_hash(payload: Any) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


class IdempotencyService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def lookup(self, actor_id: str, endpoint: str, key: str, payload: Any) -> tuple[int, dict[str, Any]] | None:
        """Return the stored (status, body) for a replay, None when the key is new.

        Raises IDEMPOTENCY_KEY_REUSED (409) when the key was used with a different request.
        """
        row = self.db.scalar(
            select(IdempotencyRecord).where(
                IdempotencyRecord.actor_id == actor_id,
                IdempotencyRecord.endpoint == endpoint,
                IdempotencyRecord.idempotency_key == key,
            )
        )
        if row is None or row.expires_at <= utcnow():
            return None
        if row.request_hash != request_hash(payload):
            raise ConflictError("IDEMPOTENCY_KEY_REUSED")
        return row.response_status, row.response_json

    def store(
        self, actor_id: str, endpoint: str, key: str, payload: Any, status: int, body: dict[str, Any]
    ) -> IdempotencyRecord:
        self.db.execute(
            delete(IdempotencyRecord).where(
                IdempotencyRecord.actor_id == actor_id,
                IdempotencyRecord.endpoint == endpoint,
                IdempotencyRecord.idempotency_key == key,
                IdempotencyRecord.expires_at <= utcnow(),
            )
        )
        row = IdempotencyRecord(
            actor_id=actor_id,
            endpoint=endpoint,
            idempotency_key=key,
            request_hash=request_hash(payload),
            response_status=status,
            response_json=body,
            expires_at=utcnow() + timedelta(hours=get_settings().IDEMPOTENCY_TTL_HOURS),
        )
        self.db.add(row)
        self.db.flush()
        return row
