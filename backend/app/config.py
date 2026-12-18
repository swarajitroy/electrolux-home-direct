"""Typed application settings. Every business value (market, currency, periods, support) is configuration."""
from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PRODUCTION_LIKE = {"production", "prod", "staging", "live", "preprod"}
PLACEHOLDER_MARKERS = ("change-me", "changeme", "dev-only", "placeholder", "secret-key", "example")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    DATABASE_URL: str = "sqlite:///./app.db"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    SEED_ON_START: bool = False
    CHECK_MIGRATIONS_ON_START: bool = True

    JWT_SECRET_KEY: str = "dev-only-jwt-secret-change-me-0123456789abcdef"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 480
    SESSION_INACTIVITY_MINUTES: int = 30
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    SEED_DEFAULT_PASSWORD: str = "HomeDirect!2026"
    BCRYPT_ROUNDS: int = 12
    EVIDENCE_SIGNING_KEY: str = "dev-only-evidence-signing-key-0123456789"
    PARTNER_CALLBACK_SECRET: str = "dev-only-partner-callback-secret-0123456789"

    EVIDENCE_STORAGE_DIR: str = "./storage/evidence"
    EVIDENCE_MAX_BYTES: int = 5 * 1024 * 1024
    EVIDENCE_ALLOWED_TYPES: str = "image/jpeg,image/png,image/webp"
    EVIDENCE_URL_TTL_SECONDS: int = 300
    QUOTE_HOLD_MINUTES: int = 15
    FIT_DOORWAY_MARGIN_MM: int = 20
    FIT_VENTILATION_MIN_MM: int = 50

    MARKET: str = "SAMPLE"
    CURRENCY: str = "EUR"
    LOCALE: str = "en-GB"
    STATUTORY_PERIOD_DAYS: int = 30
    CAPTURE_EVENT: Literal["dispatch", "delivery"] = "delivery"

    SUPPORT_HOURS: str = "Mon-Fri 08:00-18:00 (sample configuration)"
    SUPPORT_PHONE: str = "+00 000 000 0000"
    SUPPORT_EMAIL: str = "support@homedirect.test"
    SUPPORT_CHANNELS: str = "phone,email,chat"

    ADAPTER_MODE: Literal["stub"] = "stub"

    LOGIN_RATE_LIMIT_ENABLED: bool = True
    LOGIN_RATE_LIMIT_ATTEMPTS: int = 10
    LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = 60
    IDEMPOTENCY_TTL_HOURS: int = 24
    WORK_LEASE_SECONDS: int = 60
    WORK_MAX_ATTEMPTS: int = 5

    @property
    def is_production_like(self) -> bool:
        return self.ENVIRONMENT.strip().lower() in PRODUCTION_LIKE

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip() and o.strip() != "*"]

    @property
    def evidence_allowed_types(self) -> list[str]:
        return [t.strip().lower() for t in self.EVIDENCE_ALLOWED_TYPES.split(",") if t.strip()]

    @property
    def support_channel_list(self) -> list[str]:
        return [c.strip() for c in self.SUPPORT_CHANNELS.split(",") if c.strip()]

    @model_validator(mode="after")
    def _validate(self) -> Settings:
        if self.BCRYPT_ROUNDS < 12:
            raise ValueError("BCRYPT_ROUNDS must be >= 12")
        if not self.JWT_SECRET_KEY or len(self.JWT_SECRET_KEY) < 16:
            raise ValueError("JWT_SECRET_KEY must be set (>= 16 characters)")
        if self.is_production_like:
            if self.DEBUG:
                raise ValueError("DEBUG must be false in production-like environments")
            for name in ("JWT_SECRET_KEY", "EVIDENCE_SIGNING_KEY", "PARTNER_CALLBACK_SECRET", "SEED_DEFAULT_PASSWORD"):
                value = getattr(self, name).lower()
                if any(marker in value for marker in PLACEHOLDER_MARKERS) or len(value) < 16:
                    raise ValueError(f"{name} is a placeholder or too short; set a real secret for this environment")
            if "*" in self.CORS_ORIGINS:
                raise ValueError("CORS_ORIGINS must be an explicit allow-list in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


def reset_settings_cache() -> None:
    get_settings.cache_clear()
