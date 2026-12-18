"""CatalogueEligibilityService (FR-001): serviceable, approved, in stock, at or above the price floor."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.adapters import call_with_retry
from app.adapters.erp import ErpAvailabilityAdapter
from app.adapters.pim import PimAdapter, PimProduct
from app.models.policy import ApprovedPolicyConfiguration
from app.schemas.catalogue import (
    EarliestWindowOut,
    EligibilityRequest,
    EligibilityResponse,
    FilterCounts,
    OfferOut,
)
from app.services.audit_service import AuditService
from app.services.capacity_service import CapacityService
from app.services.policy_configuration_service import ApprovedConfigurationService

NO_GUARDRAIL = "unconfigured"


def fits(product: PimProduct, dimensions: dict[str, float] | None) -> bool:
    """True only when every supplied cut-out dimension is known and at least the product's need."""
    if not dimensions:
        return False
    known = [k for k in dimensions if k in product.cutout_mm]
    if not known:
        return False
    return all(dimensions[k] >= product.cutout_mm[k] for k in known)


class CatalogueEligibilityService:
    def __init__(
        self, db: Session, pim: PimAdapter, erp: ErpAvailabilityAdapter, capacity: CapacityService
    ) -> None:
        self.audit = AuditService(db)
        self.config = ApprovedConfigurationService(db)
        self.pim = pim
        self.erp = erp
        self.capacity = capacity

    def _empty(self, version: str = NO_GUARDRAIL) -> EligibilityResponse:
        return EligibilityResponse(
            offers=[], guardrail_version=version, filter_counts=FilterCounts(all=0, fits_space=0, compact=0), hidden_count=0
        )

    def evaluate(self, req: EligibilityRequest, correlation_id: str) -> EligibilityResponse:
        market = req.market
        assortment = self.config.active(market, "assortment")
        floors = self.config.active(market, "price_floor")
        if assortment is None or floors is None:
            return self._empty()
        version = self._guardrail_version(assortment, floors)
        zone = self.capacity.resolve_zone(req.postcode, correlation_id)
        if zone is None:
            return self._empty(version)

        listed = set(assortment.value_json.get("skus", []))
        floor_map: dict[str, int] = floors.value_json.get("floors", {})
        products = call_with_retry(lambda: self.pim.list_products(market, correlation_id))
        products = [p for p in products if p.sku in listed]
        in_stock = call_with_retry(lambda: self.erp.available_skus(market, [p.sku for p in products], correlation_id))

        offers: list[tuple[PimProduct, OfferOut]] = []
        hidden = 0
        for p in products:
            if p.sku not in in_stock:
                continue
            floor = floor_map.get(p.sku)
            if floor is None or p.price_minor < floor:
                hidden += 1
                self.audit.record(
                    action="catalogue.offer_suppressed",
                    entity_type="sku",
                    entity_id=p.sku,
                    outcome="denied",
                    severity="warning",
                    correlation_id=correlation_id,
                    details={
                        "market": market,
                        "price_minor": p.price_minor,
                        "price_floor_minor": floor,
                        "guardrail_version": version,
                    },
                )
                continue
            window = self.capacity.earliest_window(zone, p.size_class)
            offers.append(
                (
                    p,
                    OfferOut(
                        sku=p.sku,
                        name=p.name,
                        model_reference=p.model_reference,
                        category=p.category,
                        size_class=p.size_class,
                        attributes=p.attributes,
                        price_minor=p.price_minor,
                        currency=p.currency,
                        fits_space=fits(p, req.dimensions),
                        earliest_window=(
                            EarliestWindowOut(id=window.id, starts_at=window.starts_at, ends_at=window.ends_at)
                            if window
                            else None
                        ),
                    ),
                )
            )

        counts = FilterCounts(
            all=len(offers),
            fits_space=sum(1 for _, o in offers if o.fits_space),
            compact=sum(1 for _, o in offers if o.attributes.get("compact") is True),
        )
        selected = [o for _, o in offers if self._passes(o, req.filter)]
        return EligibilityResponse(offers=selected, guardrail_version=version, filter_counts=counts, hidden_count=hidden)

    @staticmethod
    def _passes(offer: OfferOut, selected: str) -> bool:
        if selected == "fits_space":
            return offer.fits_space
        if selected == "compact":
            return offer.attributes.get("compact") is True
        return True

    @staticmethod
    def _guardrail_version(assortment: ApprovedPolicyConfiguration, floors: ApprovedPolicyConfiguration) -> str:
        return f"assortment:{assortment.version}:{assortment.value_hash[:8]}+price_floor:{floors.version}:{floors.value_hash[:8]}"



