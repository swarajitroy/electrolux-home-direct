"""Append-only audit trail. Flushes into the caller's transaction; the caller commits."""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import BadRequestError
from app.core.timeutil import utcnow
from app.models.platform import SEVERITIES, AuditLog
from app.models.user import User


class AuditService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def record(
        self,
        *,
        action: str,
        entity_type: str,
        entity_id: object,
        outcome: str,
        correlation_id: str,
        severity: str = "info",
        actor: User | None = None,
        actor_id: str | None = None,
        actor_role: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> AuditLog:
        if severity not in SEVERITIES:
            raise BadRequestError("BAD_REQUEST", f"invalid audit severity {severity}")
        if actor is not None:
            actor_id = actor_id or str(actor.id)
            actor_role = actor_role or actor.role
        row = AuditLog(
            actor_id=actor_id,
            actor_role=actor_role,
            severity=severity,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id),
            outcome=outcome,
            correlation_id=correlation_id,
            details_json=details or {},
            occurred_at=utcnow(),
        )
        self.db.add(row)
        self.db.flush()
        return row
