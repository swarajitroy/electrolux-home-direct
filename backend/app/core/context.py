"""Correlation id helpers."""
from __future__ import annotations

import re
import uuid

CORRELATION_HEADER = "X-Correlation-ID"
_VALID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")


def new_correlation_id() -> str:
    return uuid.uuid4().hex


def sanitize_correlation_id(value: str | None) -> str:
    if value and _VALID.match(value):
        return value
    return new_correlation_id()
