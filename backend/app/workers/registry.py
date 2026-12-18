"""Handler registry. Tasks register handlers by event type / work type; the runner never changes."""
from __future__ import annotations

from collections.abc import Callable

from sqlalchemy.orm import Session

from app.models.platform import OutboxEvent, WorkItem

EventHandler = Callable[[Session, OutboxEvent], None]
WorkHandler = Callable[[Session, WorkItem], None]

_event_handlers: dict[str, list[EventHandler]] = {}
_work_handlers: dict[str, WorkHandler] = {}


def register_event_handler(event_type: str, handler: EventHandler) -> None:
    handlers = _event_handlers.setdefault(event_type, [])
    if handler not in handlers:
        handlers.append(handler)


def register_work_handler(work_type: str, handler: WorkHandler) -> None:
    _work_handlers[work_type] = handler


_defaults_loaded = False


def _load_defaults() -> None:
    """Register the built-in handlers once (imported lazily to avoid import cycles)."""
    global _defaults_loaded
    if _defaults_loaded:
        return
    _defaults_loaded = True
    from app.workers.handlers import (
        asset_registration,
        completion,
        evidence_processing,
        hold_expiry,
        job_sheet,
        notification,
        order_events,
        payment_capture,
    )

    hold_expiry.register()
    job_sheet.register()
    payment_capture.register()
    order_events.register()
    asset_registration.register()
    notification.register()
    evidence_processing.register()
    completion.register()


def event_handlers(event_type: str) -> list[EventHandler]:
    _load_defaults()
    return list(_event_handlers.get(event_type, []))


def work_handler(work_type: str) -> WorkHandler | None:
    _load_defaults()
    return _work_handlers.get(work_type)


def clear_registry() -> None:
    global _defaults_loaded
    _defaults_loaded = False
    _event_handlers.clear()
    _work_handlers.clear()
