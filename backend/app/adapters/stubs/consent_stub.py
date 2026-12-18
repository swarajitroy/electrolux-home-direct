"""Consent stub: reads the consent the customer gave at registration (user.consent_messages)."""
from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.adapters.consent import ConsentDecision
from app.models.user import User


class DbConsentStub:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_consent(self, customer_id: uuid.UUID | int, channel: str) -> ConsentDecision:
        user = self.db.get(User, customer_id)
        if user is None or user.consent_recorded_at is None:
            return "not_found"
        return "granted" if user.consent_messages else "withdrawn"
