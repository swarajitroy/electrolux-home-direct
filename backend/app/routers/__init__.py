"""Router registry: the ONLY place routers are listed. app.main mounts them under /api/v1.

Later tasks append their router module here; routers declare resource paths only.
"""
from __future__ import annotations

from fastapi import APIRouter

from app.routers import (
    assets,
    auth,
    capacity,
    catalogue,
    checkout,
    config,
    damage_cases,
    delivery_evidence,
    dispatch,
    evidence,
    fit,
    job_sheets,
    order_status,
    orders,
    payments,
    policy,
    sandbox_psp,
)

API_PREFIX = "/api/v1"

api_routers: list[APIRouter] = [
    auth.router,
    config.router,
    catalogue.router,
    capacity.router,
    fit.router,
    damage_cases.router,
    evidence.router,
    checkout.router,
    job_sheets.router,
    payments.router,
    orders.router,
    dispatch.router,
    assets.router,
    delivery_evidence.router,
    order_status.router,
    policy.router,
]


def sandbox_routers(environment_is_production_like: bool) -> list[APIRouter]:
    """Local stand-ins (payment provider) exist only outside production-like environments."""
    return [] if environment_is_production_like else [sandbox_psp.router]
