"""Sandbox payment provider (non-production only): hosted card fields, token issue and a terms page."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field

from app.adapters.stubs.sandbox_psp import TEST_CARDS, issue_token, outcome_for_card
from app.config import get_settings
from app.core.errors import AppError

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"

router = APIRouter(prefix="/sandbox/psp", tags=["sandbox-psp"])


class SandboxTokenRequest(BaseModel):
    """Test numbers only: anything that is not one of the provider's public test numbers is refused."""

    model_config = ConfigDict(extra="forbid")

    test_card: str = Field(min_length=12, max_length=23)


class SandboxTokenResponse(BaseModel):
    token: str
    outcome: str


def _js(value: object) -> str:
    """JSON safe to embed inside a script element."""
    return json.dumps(value).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _allowed_origins() -> list[str]:
    return get_settings().cors_origin_list


@router.get("/hosted-fields", response_class=HTMLResponse)
def hosted_fields(origin: str = Query(default="", max_length=200)) -> HTMLResponse:
    origins = _allowed_origins()
    parent = origin if origin in origins else (origins[0] if origins else "")
    cards = [{"number": n, "outcome": o} for n, o in TEST_CARDS.items()]
    page = (
        (TEMPLATES / "sandbox_hosted_fields.html").read_text(encoding="utf-8")
        .replace("__PARENT_ORIGIN__", _js(parent))
        .replace("__TEST_CARDS__", _js(cards))
    )
    ancestors = " ".join(origins) or "'self'"
    csp = (
        "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; "
        f"form-action 'none'; base-uri 'none'; frame-ancestors {ancestors}"
    )
    return HTMLResponse(page, headers={"Content-Security-Policy": csp})


@router.post("/tokens", response_model=SandboxTokenResponse, status_code=201)
def create_token(body: SandboxTokenRequest) -> SandboxTokenResponse:
    outcome = outcome_for_card(body.test_card)
    if outcome is None:
        raise AppError("VALIDATION_ERROR", "Use one of the sandbox test card numbers")
    return SandboxTokenResponse(token=issue_token(outcome), outcome=outcome)


@router.get("/terms", response_class=HTMLResponse)
def terms() -> HTMLResponse:
    csp = "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'"
    page = (TEMPLATES / "sandbox_payment_terms.html").read_text(encoding="utf-8")
    return HTMLResponse(page, headers={"Content-Security-Policy": csp})
