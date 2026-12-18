"""CheckoutCompositionService: server-side itemised quote plus a unique capacity hold (FR-004)."""
from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy.orm import Session

from app.adapters import call_with_retry
from app.adapters.erp import ErpAvailabilityAdapter
from app.adapters.pim import PimAdapter
from app.adapters.tms_capacity import TmsCapacityAdapter
from app.config import get_settings
from app.core.errors import ConflictError, NotFoundError, PermissionDeniedError
from app.core.timeutil import utcnow
from app.models.commerce import CapacityHold, CheckoutQuote, FitCheck
from app.models.user import User
from app.repositories.checkout_repository import CheckoutRepository
from app.schemas.checkout import (
    CheckoutQuoteRequest,
    CheckoutQuoteResponse,
    FeeExplanation,
    QuoteAmounts,
    QuoteServices,
)
from app.services.audit_service import AuditService
from app.services.outbox_service import OutboxService
from app.services.policy_configuration_service import ApprovedConfigurationService


class CheckoutCompositionService:
    def __init__(self, db: Session, pim: PimAdapter, erp: ErpAvailabilityAdapter, tms: TmsCapacityAdapter) -> None:
        self.db = db
        self.pim = pim
        self.erp = erp
        self.tms = tms
        self.repo = CheckoutRepository(db)
        self.config = ApprovedConfigurationService(db)
        self.audit = AuditService(db)

    # -- hold lifecycle -------------------------------------------------------------------------
    def release_hold(self, hold: CapacityHold, new_status: str, correlation_id: str) -> None:
        if hold.status != "held":
            return
        call_with_retry(lambda: self.tms.release(hold.partner_reference, correlation_id))
        hold.status = new_status
        self.db.flush()

    def expire_due_holds(self, correlation_id: str) -> int:
        """Release every hold past its expiry and mark its quote expired."""
        count = 0
        for hold in self.repo.due_holds(utcnow()):
            self.release_hold(hold, "expired", correlation_id)
            quote = self.repo.quote(hold.checkout_quote_id)
            if quote is not None and quote.status == "quoted":
                quote.status = "expired"
            count += 1
        self.db.flush()
        return count

    # -- quote -----------------------------------------------------------------------------------
    def create_quote(self, req: CheckoutQuoteRequest, user: User, correlation_id: str) -> CheckoutQuoteResponse:
        settings = get_settings()
        market = settings.MARKET
        now = utcnow()
        self.expire_due_holds(correlation_id)

        assortment = self.config.active(market, "assortment")
        floors = self.config.active(market, "price_floor")
        commercial = self.config.active(market, "commercial_rule")
        if assortment is None or floors is None or commercial is None:
            raise ConflictError("CONFLICT", "Checkout is not configured for this market")
        if req.sku not in set(assortment.value_json.get("skus", [])):
            raise ConflictError("CONFLICT", "This product is not available to order")
        floor = floors.value_json.get("floors", {}).get(req.sku)

        product = next(
            (p for p in call_with_retry(lambda: self.pim.list_products(market, correlation_id)) if p.sku == req.sku), None
        )
        if product is None:
            raise NotFoundError("NOT_FOUND", "Product not found")
        if floor is None or product.price_minor < floor:
            self.audit.record(
                action="checkout.quote_rejected_below_floor", entity_type="sku", entity_id=req.sku, outcome="denied",
                severity="warning", correlation_id=correlation_id, actor=user,
                details={"price_minor": product.price_minor, "price_floor_minor": floor},
            )
            self.db.commit()
            raise ConflictError("CONFLICT", "This product cannot be sold below its price floor")
        in_stock = call_with_retry(lambda: self.erp.available_skus(market, [req.sku], correlation_id))
        if req.sku not in in_stock:
            raise ConflictError("CONFLICT", "This product is out of stock")

        zone = call_with_retry(lambda: self.tms.resolve_zone(req.postcode, correlation_id))
        window = self.repo.window(req.window_id)
        if window is None:
            raise NotFoundError("NOT_FOUND", "Delivery window not found")
        if zone is None or window.postcode_zone != zone or window.size_class != product.size_class:
            raise ConflictError("CONFLICT", "The delivery window does not serve this address and product")
        if window.starts_at <= now:
            raise ConflictError("CAPACITY_UNAVAILABLE", "The delivery window is no longer available")

        if req.fit_check_id is not None:
            fit = self.db.get(FitCheck, req.fit_check_id)
            if fit is None or fit.sku != req.sku:
                raise NotFoundError("NOT_FOUND", "Fit check not found for this product")
            if fit.customer_id != user.id:
                raise PermissionDeniedError("FORBIDDEN", "Fit check belongs to another customer")

        fees: dict[str, int] = commercial.value_json.get("fees_minor", {})
        installation = int(fees.get("installation", 0)) if req.services.installation else 0
        haul_away = int(fees.get("haul_away", 0)) if req.services.haul_away else 0
        delivery_fee = int(fees.get("delivery", 0))
        subtotal = product.price_minor + installation + haul_away
        total = subtotal + delivery_fee

        # Re-quote ("Update price"): supersede the customer's earlier quote for this product, free its hold.
        superseded: list[uuid.UUID] = []
        for old in self.repo.active_quotes(user.id, req.sku):
            old_hold = self.repo.hold_for_quote(old.id)
            if old_hold is not None:
                self.release_hold(old_hold, "released", correlation_id)
            old.status = "invalidated"
            superseded.append(old.id)
        self.db.flush()

        if window.remaining_capacity - self.repo.active_hold_count(window.id, now) <= 0:
            self.db.commit()  # keep the supersede/release already made
            raise ConflictError("CAPACITY_UNAVAILABLE", "The delivery window has no capacity left")

        expires_at = now + timedelta(minutes=settings.QUOTE_HOLD_MINUTES)
        guardrail = (
            f"assortment:{assortment.version}:{assortment.value_hash[:8]}"
            f"+price_floor:{floors.version}:{floors.value_hash[:8]}"
        )
        services_json = {
            "installation": req.services.installation,
            "haul_away": req.services.haul_away,
            "fit_check_id": str(req.fit_check_id) if req.fit_check_id else None,
            "amounts": {
                "appliance_minor": product.price_minor, "installation_minor": installation,
                "haul_away_minor": haul_away, "delivery_fee_minor": delivery_fee,
            },
            "fee_rule": {
                "rule_name": str(commercial.value_json.get("rule_id", "commercial_rule")),
                "version": commercial.version,
            },
        }
        quote = CheckoutQuote(
            id=uuid.uuid4(), customer_id=user.id, market=market, sku=req.sku, window_id=window.id,
            services_json=services_json, subtotal_minor=subtotal, total_minor=total, currency=product.currency,
            price_floor_minor=int(floor), guardrail_version=guardrail, status="quoted", expires_at=expires_at,
        )
        self.db.add(quote)
        self.db.flush()

        reference = call_with_retry(lambda: self.tms.hold(str(window.id), str(quote.id), expires_at, correlation_id))
        if reference is None:
            self.db.rollback()
            raise ConflictError("CAPACITY_UNAVAILABLE", "The delivery window could not be held")
        self.db.add(
            CapacityHold(
                id=uuid.uuid4(), checkout_quote_id=quote.id, customer_id=user.id, window_id=window.id,
                partner_reference=reference, status="held", expires_at=expires_at,
            )
        )
        OutboxService(self.db).publish(
            aggregate_type="checkout_quote", aggregate_id=quote.id, event_type="checkout_quote.created",
            payload={"quote_id": str(quote.id), "expires_at": expires_at.isoformat()}, correlation_id=correlation_id,
        )
        self.audit.record(
            action="checkout.quote_created", entity_type="checkout_quote", entity_id=quote.id, outcome="success",
            correlation_id=correlation_id, actor=user,
            details={"sku": req.sku, "total_minor": total, "superseded": [str(i) for i in superseded]},
        )
        self.db.commit()
        return self.to_response(quote, superseded)

    @staticmethod
    def to_response(quote: CheckoutQuote, superseded: list[uuid.UUID] | None = None) -> CheckoutQuoteResponse:
        data = quote.services_json
        amounts = data["amounts"]
        rule = data["fee_rule"]
        fit_id = data.get("fit_check_id")
        return CheckoutQuoteResponse(
            id=quote.id,
            sku=quote.sku,
            window_id=quote.window_id,
            services=QuoteServices(installation=data["installation"], haul_away=data["haul_away"]),
            fit_check_id=uuid.UUID(fit_id) if fit_id else None,
            amounts=QuoteAmounts(**amounts, total_minor=quote.total_minor, currency=quote.currency),
            guardrail_version=quote.guardrail_version,
            fee_explanation=FeeExplanation(
                rule_name=rule["rule_name"],
                version=rule["version"],
                text=(
                    f"Delivery fee {amounts['delivery_fee_minor']} {quote.currency} (minor units) per rule "
                    f"{rule['rule_name']} {rule['version']}; installation and haul-away apply only when selected."
                ),
            ),
            status=quote.status,
            expires_at=quote.expires_at,
            held_until=quote.expires_at,
            superseded_quote_ids=superseded or [],
        )
