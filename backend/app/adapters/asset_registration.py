"""Asset registration and serial-format contract (FR-009 / FR-010)."""
from __future__ import annotations

import re
from typing import Protocol

SERIAL_PATTERN = re.compile(r"^SAMPLE-SN-[A-Z0-9]{4,12}$")


def serial_format_valid(serial: str) -> bool:
    return SERIAL_PATTERN.fullmatch(serial) is not None


class AssetRegistrationRejected(Exception):
    """The registry refused the asset. Retrying will not help."""


class AssetRegistrationAdapter(Protocol):
    def register(self, serial_number: str, product_sku: str, customer_ref: str, correlation_id: str) -> str:
        """Register the unit to the customer; returns the registry reference. Raises on refusal or timeout."""
        ...

    def expected_order_reference(self, serial_number: str) -> str | None:
        """The order a known fixture serial belongs to, or None when the serial is not pre-assigned."""
        ...
