from __future__ import annotations

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings
from app.schemas.config import CaptureEventConfig, PublicConfig, SupportConfig

router = APIRouter(prefix="/config", tags=["config"])

CAPTURE_WORDING = {
    "dispatch": "Your payment is taken when your appliance is dispatched.",
    "delivery": "Your payment is taken when your appliance is delivered.",
}


@router.get("/public", response_model=PublicConfig)
def public_config(settings: Settings = Depends(get_settings)) -> PublicConfig:
    return PublicConfig(
        market=settings.MARKET,
        currency=settings.CURRENCY,
        locale=settings.LOCALE,
        statutory_period_days=settings.STATUTORY_PERIOD_DAYS,
        support=SupportConfig(
            hours=settings.SUPPORT_HOURS, phone=settings.SUPPORT_PHONE,
            email=settings.SUPPORT_EMAIL, channels=settings.support_channel_list,
        ),
        capture_event=CaptureEventConfig(event=settings.CAPTURE_EVENT, wording=CAPTURE_WORDING[settings.CAPTURE_EVENT]),
    )
