from __future__ import annotations

from dataclasses import replace

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters import PartnerTimeoutError
from app.adapters.stubs.erp_stub import ErpStub
from app.adapters.stubs.pim_stub import DEFAULT_PRODUCTS, PimStub
from app.adapters.stubs.tms_capacity_stub import TmsCapacityStub
from app.models.platform import AuditLog
from app.schemas.catalogue import EligibilityRequest
from app.seeds.config_rules import PRICE_FLOORS_MINOR
from app.services.capacity_service import CapacityService
from app.services.catalogue_service import CatalogueEligibilityService


def run(db: Session, pim: PimStub | None = None, erp: ErpStub | None = None, **req: object):  # type: ignore[no-untyped-def]
    from app.config import get_settings

    payload = {"postcode": "HD1 1AA", "market": get_settings().MARKET, **req}
    svc = CatalogueEligibilityService(db, pim or PimStub(), erp or ErpStub(), CapacityService(db, TmsCapacityStub()))
    return svc.evaluate(EligibilityRequest(**payload), "corr-1")  # type: ignore[arg-type]


def priced(delta: int) -> PimStub:
    sku = "WASH-8KG-A"
    products = [replace(p, price_minor=PRICE_FLOORS_MINOR[sku] + delta) if p.sku == sku else p for p in DEFAULT_PRODUCTS]
    return PimStub(products)


@pytest.mark.parametrize(("delta", "shown"), [(-1, False), (0, True), (1, True)])
def test_price_floor_boundary(seeded: Session, delta: int, shown: bool) -> None:
    res = run(seeded, pim=priced(delta))
    assert ("WASH-8KG-A" in [o.sku for o in res.offers]) is shown
    assert res.hidden_count == (0 if shown else 1)
    audits = list(seeded.scalars(select(AuditLog).where(AuditLog.action == "catalogue.offer_suppressed")))
    assert len(audits) == (0 if shown else 1)
    if audits:
        assert audits[0].severity == "warning"


def test_offer_shape_and_counts(seeded: Session) -> None:
    res = run(seeded)
    assert len(res.offers) == 5
    assert res.filter_counts.all == 5
    assert res.filter_counts.compact == 1
    assert res.guardrail_version.startswith("assortment:v1")
    fridge = next(o for o in res.offers if o.sku == "FRIDGE-FF-600")
    assert fridge.model_reference and fridge.currency == "EUR" and fridge.earliest_window is not None
    dish = next(o for o in res.offers if o.sku == "DISH-BU-60")
    assert dish.earliest_window is None


def test_unknown_postcode_returns_no_offers(seeded: Session) -> None:
    res = run(seeded, postcode="ZZ9 9ZZ")
    assert res.offers == [] and res.filter_counts.all == 0


def test_unknown_market_returns_no_offers(seeded: Session) -> None:
    assert run(seeded, market="NOWHERE").offers == []


def test_dimension_filter(seeded: Session) -> None:
    dims = {"width": 600, "height": 900, "depth": 700}
    res = run(seeded, dimensions=dims, filter="fits_space")
    assert {o.sku for o in res.offers} == {"WASH-8KG-A", "DISH-BU-60", "FRIDGE-CMP-50", "DRY-HP-8"}
    assert all(o.fits_space for o in res.offers)
    assert res.filter_counts.all == 5 and res.filter_counts.fits_space == 4


def test_no_dimensions_means_not_confirmed(seeded: Session) -> None:
    assert not any(o.fits_space for o in run(seeded).offers)


def test_compact_filter(seeded: Session) -> None:
    assert [o.sku for o in run(seeded, filter="compact").offers] == ["FRIDGE-CMP-50"]


def test_out_of_stock_is_not_offered(seeded: Session) -> None:
    res = run(seeded, erp=ErpStub(out_of_stock={"DRY-HP-8"}))
    assert "DRY-HP-8" not in [o.sku for o in res.offers]
    assert res.hidden_count == 0


def test_unlisted_sku_not_returned(seeded: Session) -> None:
    extra = replace(DEFAULT_PRODUCTS[0], sku="UNLISTED-1")
    assert "UNLISTED-1" not in [o.sku for o in run(seeded, pim=PimStub([*DEFAULT_PRODUCTS, extra])).offers]


@pytest.mark.parametrize("mode", ["timeout", "malformed"])
def test_partner_failures(seeded: Session, mode: str) -> None:
    with pytest.raises(PartnerTimeoutError):
        run(seeded, pim=PimStub(mode=mode))  # type: ignore[arg-type]
    with pytest.raises(PartnerTimeoutError):
        run(seeded, erp=ErpStub(mode=mode))  # type: ignore[arg-type]
