"""Worker runner: `python -m app.workers.runner --once` (or loop). Dispatches outbox then work items."""
from __future__ import annotations

import argparse
import time

from sqlalchemy.orm import Session

from app.core.logging import configure_logging, get_logger
from app.services.outbox_service import OutboxService
from app.services.work_queue_service import WorkQueueService
from app.workers import registry


def run_once(db: Session, batch: int = 20) -> dict[str, int]:
    log = get_logger("worker")
    stats = {"events": 0, "dead_events": 0, "work": 0, "failed_work": 0}
    outbox = OutboxService(db)
    queue = WorkQueueService(db)
    outbox.release_expired()
    queue.sweep_expired()
    for event in outbox.lease_batch(batch):
        try:
            for handler in registry.event_handlers(event.event_type):
                handler(db, event)
            outbox.mark_dispatched(event)
            stats["events"] += 1
        except Exception as exc:
            db.rollback()
            log.error("outbox_handler_failed", event_type=event.event_type, error=type(exc).__name__)
            outbox.mark_dead_letter(event)
            stats["dead_events"] += 1
    for item in queue.lease_batch(batch):
        work_fn = registry.work_handler(item.work_type)
        if work_fn is None:
            queue.fail(item, permanent=True)
            stats["failed_work"] += 1
            continue
        try:
            work_fn(db, item)
            queue.succeed(item)
            stats["work"] += 1
        except Exception as exc:
            db.rollback()
            log.error("work_handler_failed", work_type=item.work_type, error=type(exc).__name__)
            queue.fail(item)
            stats["failed_work"] += 1
    return stats


def main() -> None:
    from app.database import SessionLocal

    parser = argparse.ArgumentParser(description="Home Direct worker")
    parser.add_argument("--once", action="store_true", help="process one batch and exit")
    parser.add_argument("--interval", type=float, default=2.0)
    args = parser.parse_args()
    configure_logging()
    while True:
        with SessionLocal() as db:
            stats = run_once(db)
        get_logger("worker").info("batch", **stats)
        if args.once:
            return
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
