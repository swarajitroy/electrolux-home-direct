"""Local stand-in for the payment provider (non-production only). Handles tokens, never card numbers.

The outcome is encoded in the token: `tok_test_<outcome>_<suffix>` with outcome approve | decline | timeout |
ambiguous | capture_fail. `ambiguous` records the authorisation and then times out, so the retry must reconcile
through `get_status`.
"""
from __future__ import annotations

import secrets
from typing import Final

from app.adapters import PartnerTimeout
from app.adapters.psp import PspDeclined, PspResult

OUTCOMES: Final = ("approve", "decline", "timeout", "ambiguous", "capture_fail")

# Public provider-style test card numbers. The sandbox maps them to an outcome and the number is discarded at once.
TEST_CARDS: Final[dict[str, str]] = {
    "4242424242424242": "approve",
    "4000000000000002": "decline",
    "4000000000000044": "timeout",
    "4000000000000077": "ambiguous",
    "4000000000000341": "capture_fail",
}

FIXED_TOKENS: Final[dict[str, str]] = {f"tok_test_{o}": o for o in OUTCOMES}


def outcome_for_card(number: str) -> str | None:
    return TEST_CARDS.get("".join(ch for ch in number if ch.isdigit()))


def issue_token(outcome: str) -> str:
    return f"tok_test_{outcome}_{secrets.token_hex(4)}"


def outcome_for_token(token: str) -> str | None:
    if token in FIXED_TOKENS:
        return FIXED_TOKENS[token]
    for outcome in OUTCOMES:
        prefix = f"tok_test_{outcome}_"
        if token.startswith(prefix) and token[len(prefix):].isalnum():
            return outcome
    return None


class SandboxPspAdapter:
    def __init__(self) -> None:
        self.records: dict[str, dict[str, object]] = {}
        self.authorize_calls = 0
        self.capture_calls = 0

    def authorize(self, token: str, amount_minor: int, currency: str, provider_reference: str) -> PspResult:
        self.authorize_calls += 1
        outcome = outcome_for_token(token)
        if outcome is None or outcome == "decline":
            raise PspDeclined("declined")
        if outcome == "timeout":
            raise PartnerTimeout("psp")
        self.records[provider_reference] = {
            "status": "authorized", "amount_minor": amount_minor, "currency": currency, "outcome": outcome,
        }
        if outcome == "ambiguous":
            raise PartnerTimeout("psp")
        return PspResult(provider_reference, "authorized")

    def capture(self, provider_reference: str, amount_minor: int, currency: str) -> PspResult:
        self.capture_calls += 1
        record = self.records.get(provider_reference)
        if record is None:
            raise PspDeclined("unknown reference")
        if record["status"] == "captured":
            return PspResult(provider_reference, "captured")
        if record["outcome"] == "capture_fail":
            record["status"] = "capture_failed"
            raise PspDeclined("capture refused")
        record["status"] = "captured"
        return PspResult(provider_reference, "captured")

    def get_status(self, provider_reference: str) -> PspResult:
        record = self.records.get(provider_reference)
        if record is None:
            return PspResult(provider_reference, "unknown")
        return PspResult(provider_reference, str(record["status"]))  # type: ignore[arg-type]
