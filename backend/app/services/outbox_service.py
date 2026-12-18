"""Transactional outbox: publish in the caller's transaction, lease and dispatch after commit."""
from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.timeutil import utcnow
from app.models.platform import OutboxEvent


class OutboxService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def publish(
        self,
        *,
        aggregate_type: str,
        aggregate_id: str | uuid.UUID,
        event_type: str,
        payload: dict[str, Any],
        correlation_id: str,
        schema_version: str = "1",
    ) -> OutboxEvent:
        """Add a ready event to the session. Never commits: it lives or dies with the business write."""
        event = OutboxEvent(
            aggregate_type=aggregate_type,
            aggregate_id=str(aggregate_id),
            event_type=event_type,
            schema_version=schema_version,
            payload_json=payload,
            correlation_id=correlation_id,
            status="ready",
            occurred_at=utcnow(),
        )
        self.db.add(event)
        self.db.flush()
        return event

    def lease_batch(self, limit: int = 20) -> list[OutboxEvent]:
        now = utcnow()
        lease_until = now + timedelta(seconds=get_settings().WORK_LEASE_SECONDS)
        candidates = self.db.scalars(
            select(OutboxEvent).where(OutboxEvent.status == "ready").order_by(OutboxEvent.occurred_at).limit(limit)
        ).all()
        leased: list[OutboxEvent] = []
        for event in candidates:
            res = self.db.execute(
                update(OutboxEvent)
                .where(OutboxEvent.id == event.id, OutboxEvent.status == "ready")
                .values(status="leased", lease_expires_at=lease_until)
            )
            if res.rowcount == 1:  # type: ignore[attr-defined]
                leased.append(event)
        self.db.commit()
        for event in leased:
            self.db.refresh(event)
        return leased

    def release_expired(self) -> int:
        res = self.db.execute(
            update(OutboxEvent)
            .where(OutboxEvent.status == "leased", OutboxEvent.lease_expires_at <= utcnow())
            .values(status="ready", lease_expires_at=None)
        )
        self.db.commit()
        return int(res.rowcount)  # type: ignore[attr-defined]

    def mark_dispatched(self, event: OutboxEvent) -> None:
        event.status = "dispatched"
        event.lease_expires_at = None
        self.db.commit()

    def mark_dead_letter(self, event: OutboxEvent) -> None:
        event.status = "dead_letter"
        event.lease_expires_at = None
        self.db.commit()
