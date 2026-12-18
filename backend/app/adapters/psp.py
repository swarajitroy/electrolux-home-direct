"""Payment-provider adapter contract (FR-005, FR-011). Token-only: no card data crosses this boundary."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

PspStatus = Literal["authorized", "declined", "captured", "capture_failed", "unknown"]


class PspDeclined(Exception):
    """The provider declined the authorisation or capture. Retrying with the same token will not help."""


@dataclass(frozen=True)
class PspResult:
    provider_reference: str
    status: PspStatus


class PspAdapter(Protocol):
    def authorize(self, token: str, amount_minor: int, currency: str, provider_reference: str) -> PspResult:
        """Authorise. Raises PspDeclined, or PartnerTimeout when the outcome is not known (single attempt)."""
        ...

    def capture(self, provider_reference: str, amount_minor: int, currency: str) -> PspResult:
        """Capture a prior authorisation. Raises PspDeclined or PartnerTimeout."""
        ...

    def get_status(self, provider_reference: str) -> PspResult:
        """Read the provider's view of a reference; status `unknown` when the provider has no record."""
        ...
