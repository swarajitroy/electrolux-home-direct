"""Work item queue: lease, expiry sweeper, attempts, dead-letter."""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.errors import BadRequestError
from app.core.timeutil import utcnow
from app.models.platform import WORK_TYPES, WorkItem


class WorkQueueService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def enqueue(self, work_type: str, payload: dict[str, Any]) -> WorkItem:
        """Add a ready item to the caller's transaction (no commit)."""
        if work_type not in WORK_TYPES:
            raise BadRequestError("BAD_REQUEST", f"unknown work type {work_type}")
        item = WorkItem(work_type=work_type, payload_json=payload, status="ready", attempt_count=0)
        self.db.add(item)
        self.db.flush()
        return item

    def lease_batch(self, limit: int = 20) -> list[WorkItem]:
        lease_until = utcnow() + timedelta(seconds=get_settings().WORK_LEASE_SECONDS)
        candidates = self.db.scalars(
            select(WorkItem)
            .where(WorkItem.status.in_(("ready", "retryable_failure")))
            .order_by(WorkItem.created_at)
            .limit(limit)
        ).all()
        leased: list[WorkItem] = []
        for item in candidates:
            res = self.db.execute(
                update(WorkItem)
                .where(WorkItem.id == item.id, WorkItem.status.in_(("ready", "retryable_failure")))
                .values(status="leased", lease_expires_at=lease_until, attempt_count=WorkItem.attempt_count + 1)
            )
            if res.rowcount == 1:  # type: ignore[attr-defined]
                leased.append(item)
        self.db.commit()
        for item in leased:
            self.db.refresh(item)
        return leased

    def sweep_expired(self) -> int:
        """Expired leases return to retryable_failure, or dead-letter once attempts are exhausted."""
        max_attempts = get_settings().WORK_MAX_ATTEMPTS
        expired = self.db.scalars(
            select(WorkItem).where(WorkItem.status == "leased", WorkItem.lease_expires_at <= utcnow())
        ).all()
        for item in expired:
            item.status = "dead_letter" if item.attempt_count >= max_attempts else "retryable_failure"
            item.lease_expires_at = None
        self.db.commit()
        return len(expired)

    def succeed(self, item: WorkItem) -> None:
        item.status = "succeeded"
        item.lease_expires_at = None
        self.db.commit()

    def fail(self, item: WorkItem, *, permanent: bool = False) -> None:
        exhausted = item.attempt_count >= get_settings().WORK_MAX_ATTEMPTS
        item.status = "dead_letter" if (permanent or exhausted) else "retryable_failure"
        item.lease_expires_at = None
        self.db.commit()
