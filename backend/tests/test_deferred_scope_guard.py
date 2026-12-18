# ruff: noqa: E501
"""Guard: nothing for FR-017..FR-041 exists, and every route lives under /api/v1."""
from __future__ import annotations

import re

from app.main import create_app
from app.models.base import Base
from app.models.platform import WORK_TYPES

DEFERRED_WORDS = (
    "return", "refund", "exchange", "subscription", "trade_in", "trade-in", "tradein", "consumable", "recall",
    "reschedul", "cancel", "warranty", "loyalty", "voucher", "end_of_life", "end-of-life", "my_appliances", "my-appliances",
)
ALLOWED_PATHS = ("/health", "/metrics")


def _paths() -> list[str]:
    return list(create_app().openapi()["paths"])


def test_every_business_route_is_under_api_v1() -> None:
    for path in _paths():
        assert path.startswith("/api/v1/") or path in ALLOWED_PATHS or path.startswith("/health"), path


def test_no_deferred_routes() -> None:
    for path in _paths():
        low = path.lower()
        assert not any(w in low for w in DEFERRED_WORDS), path


def test_no_deferred_tables_or_work_types() -> None:
    names = list(Base.metadata.tables) + list(WORK_TYPES)
    for name in names:
        assert not any(w in name.lower() for w in DEFERRED_WORDS), name


def test_no_deferred_event_types() -> None:
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "app"
    events = set()
    for f in root.rglob("*.py"):
        events |= set(re.findall(r'event_type="([a-z_.]+)"', f.read_text(encoding="utf-8")))
    assert events
    for e in events:
        assert not any(w in e for w in DEFERRED_WORDS), e
