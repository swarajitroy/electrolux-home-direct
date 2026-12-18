"""Partner adapter contracts: shared errors, timeout budget and the retry wrapper (LLD 7.2: 2 s, 1 retry)."""
from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from app.core.errors import AppError

ATTEMPT_TIMEOUT_SECONDS = 2.0
MAX_ATTEMPTS = 2  # one call plus one retry

T = TypeVar("T")


class PartnerTimeout(Exception):
    """A partner call exceeded the attempt timeout."""


class PartnerMalformedResponse(Exception):
    """A partner returned a payload that does not match the contract."""


class PartnerTimeoutError(AppError):
    default_code = "PARTNER_TIMEOUT"


def call_with_retry(fn: Callable[[], T]) -> T:
    """Run a partner call; retry once on timeout, then surface 503 PARTNER_TIMEOUT. Malformed -> 503 too."""
    last: Exception | None = None
    for _ in range(MAX_ATTEMPTS):
        try:
            return fn()
        except PartnerTimeout as exc:
            last = exc
        except PartnerMalformedResponse as exc:
            raise PartnerTimeoutError("PARTNER_TIMEOUT", "Partner returned an unusable response") from exc
    raise PartnerTimeoutError("PARTNER_TIMEOUT", "Partner did not respond in time") from last
