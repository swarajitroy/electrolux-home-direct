from __future__ import annotations

from app.adapters import PartnerTimeout
from app.adapters.asset_registration import AssetRegistrationRejected

# Fixture serials the crew can scan, and the order each belongs to.
KNOWN_SERIALS: dict[str, str] = {
    "SAMPLE-SN-4471": "HD-SAMPLE-0001",
    "SAMPLE-SN-4402": "HD-SAMPLE-0002",
    "SAMPLE-SN-4403": "HD-SAMPLE-0004",
}


class AssetRegistrationStub:
    """Registers by default; serials ending FAIL are refused and ending TOUT time out."""

    def __init__(self) -> None:
        self.calls = 0

    def register(self, serial_number: str, product_sku: str, customer_ref: str, correlation_id: str) -> str:
        self.calls += 1
        if serial_number.endswith("TOUT"):
            raise PartnerTimeout("asset_registration")
        if serial_number.endswith("FAIL"):
            raise AssetRegistrationRejected("registry refused the asset")
        return f"REG-{serial_number}"

    def expected_order_reference(self, serial_number: str) -> str | None:
        return KNOWN_SERIALS.get(serial_number)
