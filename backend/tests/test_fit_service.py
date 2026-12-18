from __future__ import annotations

from app.adapters.stubs.pim_stub import DEFAULT_PRODUCTS
from app.schemas.fit import FitCheckRequest
from app.services.fit_service import evaluate_fit

FRIDGE = next(p for p in DEFAULT_PRODUCTS if p.sku == "FRIDGE-FF-600")


def _req(**kw: object) -> FitCheckRequest:
    data: dict[str, object] = dict(sku=FRIDGE.sku, cutout_width_mm=600, cutout_height_mm=1850, cutout_depth_mm=640)
    data.update(kw)
    return FitCheckRequest(**data)  # type: ignore[arg-type]


def test_fits() -> None:
    assert evaluate_fit(FRIDGE, _req(ventilation_gap_mm=60, doorway_width_mm=800)) == ("fits", [])


def test_fits_with_kit_on_access_issues() -> None:
    result, reasons = evaluate_fit(FRIDGE, _req(door_swing_clear=False, has_stairs=True))
    assert result == "fits_with_kit"
    assert "door_swing_blocked" in reasons and "stairs_without_lift" in reasons


def test_lift_removes_stairs_issue() -> None:
    assert evaluate_fit(FRIDGE, _req(has_stairs=True, has_lift=True))[0] == "fits"


def test_does_not_fit_small_cutout_or_doorway() -> None:
    assert evaluate_fit(FRIDGE, _req(cutout_width_mm=500))[0] == "does_not_fit"
    assert evaluate_fit(FRIDGE, _req(doorway_width_mm=550))[0] == "does_not_fit"
