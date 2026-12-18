"""Import every model so Base.metadata is complete (Alembic and tests rely on this)."""
from app.models.base import Base
from app.models.commerce import (
    CapacityHold,
    CapacityWindow,
    CheckoutQuote,
    DeliveryBooking,
    FitCheck,
    NotificationDelivery,
    Order,
    OrderLine,
    PaymentAttempt,
    ProcessedPartnerEvent,
)
from app.models.fulfilment import Asset, CaseEvidence, FulfilmentEvidence, JobSheetVersion, PostPurchaseCase
from app.models.platform import (
    AuditLog,
    DataRightsRequest,
    IdempotencyRecord,
    OutboxEvent,
    Session,
    WorkItem,
)
from app.models.policy import ApprovedPolicyConfiguration, PolicyDecision, PolicyRuleVersion
from app.models.user import User

__all__ = [
    "ApprovedPolicyConfiguration", "Asset", "AuditLog", "Base", "CapacityHold", "CapacityWindow",
    "CaseEvidence", "CheckoutQuote", "DataRightsRequest", "DeliveryBooking", "FitCheck",
    "FulfilmentEvidence", "IdempotencyRecord", "JobSheetVersion", "NotificationDelivery", "Order",
    "OrderLine", "OutboxEvent", "PaymentAttempt", "PolicyDecision", "PolicyRuleVersion",
    "PostPurchaseCase", "ProcessedPartnerEvent", "Session", "User", "WorkItem",
]
