"""hold_expiry: releases capacity holds past their expiry and expires their quotes.

Runs on the worker as an outbox event handler. checkout_quote.created is published with each quote; any
worker pass that handles one sweeps every due hold, so abandoned quotes are released without a customer call.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.platform import OutboxEvent
from app.workers import registry

EVENT_TYPES = ("capacity_hold.expiry_check", "checkout_quote.created")


def handle(db: Session, event: OutboxEvent) -> None:
    from app.routers.capacity import get_tms_adapter
    from app.routers.catalogue import get_erp_adapter, get_pim_adapter
    from app.services.checkout_service import CheckoutCompositionService

    CheckoutCompositionService(db, get_pim_adapter(), get_erp_adapter(), get_tms_adapter()).expire_due_holds(
        event.correlation_id
    )
    db.commit()


def register() -> None:
    for event_type in EVENT_TYPES:
        registry.register_event_handler(event_type, handle)
