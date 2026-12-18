"""Read-only service-management lookup contract (FR-010). Never mutates anything."""
from __future__ import annotations

from typing import Protocol

TIMEOUT_SECONDS = 2.0
MAX_ATTEMPTS = 2


class ServiceManagementUnavailable(Exception):
    """The service-management system is down or answered 5xx."""


class ServiceManagementRejected(Exception):
    """The request was refused (4xx). Retrying will not help."""


class ServiceManagementProtocolError(Exception):
    """The answer did not match the contract. Retrying will not help."""


class ServiceManagementAdapter(Protocol):
    def lookup(self, order_reference: str, correlation_id: str) -> bool:
        """True when a service reference exists for the order, False when absent. Typed errors otherwise."""
        ...
