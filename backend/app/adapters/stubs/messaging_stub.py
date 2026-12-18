"""Messaging stub. Order references ending -MSGTRANSIENT fail transiently, -MSGTERMINAL fail terminally."""
from __future__ import annotations

import uuid

from app.adapters.messaging import MessagingTerminalError, MessagingTransientError, SendResult


class MessagingStub:
    provider_name = "stub-messaging"

    def __init__(self) -> None:
        self.sent: list[dict[str, str | int]] = []

    def send(self, *, customer_id: int, channel: str, body: str, order_reference: str) -> SendResult:
        if order_reference.endswith("-MSGTRANSIENT"):
            raise MessagingTransientError("PROVIDER_TRANSIENT")
        if order_reference.endswith("-MSGTERMINAL"):
            raise MessagingTerminalError("PROVIDER_REJECTED")
        self.sent.append({"customer_id": customer_id, "channel": channel, "body": body, "order": order_reference})
        return SendResult(self.provider_name, f"MSG-{uuid.uuid4().hex[:12]}")
