"""ConsentAdapter contract: is this customer allowed to be messaged on this channel?"""
from __future__ import annotations

import uuid
from typing import Literal, Protocol

ConsentDecision = Literal["granted", "withdrawn", "not_found"]


class ConsentAdapter(Protocol):
    def get_consent(self, customer_id: uuid.UUID | int, channel: str) -> ConsentDecision: ...
