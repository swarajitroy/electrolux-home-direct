# ruff: noqa: E501
"""Mounted routes compared with the LLD Appendix A operations plus documented supporting reads."""
from __future__ import annotations

from app.main import create_app

APPENDIX_A = {
    ("post", "/api/v1/catalogue/eligibility"),
    ("post", "/api/v1/capacity/windows/query"),
    ("post", "/api/v1/fit-checks"),
    ("post", "/api/v1/checkout/quotes"),
    ("post", "/api/v1/payments/authorizations"),
    ("post", "/api/v1/orders"),
    ("post", "/api/v1/orders/{order_id}/capacity-reservations"),
    ("post", "/api/v1/orders/{order_id}/dispatch-scans"),
    ("post", "/api/v1/payments/{payment_id}/capture"),
    ("post", "/api/v1/orders/{order_id}/delivery-evidence"),
    ("post", "/api/v1/damage-cases"),
    ("post", "/api/v1/damage-cases/{case_id}/evaluations"),
}
SUPPORTING = {
    ("post", "/api/v1/auth/login"), ("post", "/api/v1/auth/logout"), ("get", "/api/v1/auth/me"),
    ("get", "/api/v1/config/public"),
    ("get", "/api/v1/orders"), ("get", "/api/v1/orders/{order_id}"),
    ("get", "/api/v1/orders/{order_id}/job-sheet"), ("get", "/api/v1/orders/{order_id}/asset"),
    ("get", "/api/v1/orders/{order_id}/evidence"), ("get", "/api/v1/orders/{order_id}/status"),
    ("get", "/api/v1/damage-cases/{case_id}"),
    ("post", "/api/v1/evidence/uploads"), ("get", "/api/v1/evidence/{reference}/url"),
    ("get", "/api/v1/evidence/{reference}/content"),
    ("get", "/api/v1/sandbox/psp/hosted-fields"), ("get", "/api/v1/sandbox/psp/terms"), ("post", "/api/v1/sandbox/psp/tokens"),
}
OPS = {("get", "/health"), ("get", "/health/ready"), ("get", "/metrics")}


def _mounted() -> set[tuple[str, str]]:
    return {(m, p) for p, ops in create_app().openapi()["paths"].items() for m in ops}


def test_every_appendix_a_operation_is_mounted() -> None:
    assert APPENDIX_A <= _mounted()


def test_no_undocumented_routes() -> None:
    assert _mounted() - APPENDIX_A - SUPPORTING - OPS == set()


def test_documented_support_routes_exist() -> None:
    assert SUPPORTING <= _mounted()
