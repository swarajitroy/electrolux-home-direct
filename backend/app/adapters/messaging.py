"""MessagingAdapter contract: sends one message through a provider."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class MessagingTransientError(Exception):
    """Provider is temporarily unavailable; the send may be retried."""

    def __init__(self, code: str = "PROVIDER_TRANSIENT") -> None:
        super().__init__(code)
        self.code = code


class MessagingTerminalError(Exception):
    """Provider refused the message; retrying will not help."""

    def __init__(self, code: str = "PROVIDER_REJECTED") -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class SendResult:
    provider_name: str
    provider_reference: str


class MessagingAdapter(Protocol):
    def send(self, *, customer_id: int, channel: str, body: str, order_reference: str) -> SendResult: ...
