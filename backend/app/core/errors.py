"""Domain errors and the code -> HTTP map (LLD 7.1)."""
from __future__ import annotations

ERROR_HTTP: dict[str, int] = {
    "BAD_REQUEST": 400,
    "UNAUTHENTICATED": 401,
    "FORBIDDEN": 403,
    "NOT_FOUND": 404,
    "CONFLICT": 409,
    "CAPACITY_UNAVAILABLE": 409,
    "PAYMENT_AUTHORIZATION_FAILED": 409,
    "IDEMPOTENCY_KEY_REUSED": 409,
    "SERIAL_MISMATCH": 409,
    "EVIDENCE_INCOMPLETE": 409,
    "POLICY_PRECONDITION_FAILED": 409,
    "VALIDATION_ERROR": 422,
    "RATE_LIMITED": 429,
    "PARTNER_REJECTED": 502,
    "PARTNER_TIMEOUT": 503,
    "SERVICE_MANAGEMENT_UNAVAILABLE": 503,
    "SERVICE_UNAVAILABLE": 503,
    "INTERNAL_ERROR": 500,
}


class AppError(Exception):
    """Base domain error. `code` is the stable client-facing detail."""

    default_code = "BAD_REQUEST"

    def __init__(self, code: str | None = None, message: str | None = None, headers: dict[str, str] | None = None):
        self.code = code or self.default_code
        self.message = message or self.code
        self.headers = headers or {}
        super().__init__(self.message)

    @property
    def status_code(self) -> int:
        return ERROR_HTTP.get(self.code, 400)


class BadRequestError(AppError):
    default_code = "BAD_REQUEST"


class AuthenticationError(AppError):
    default_code = "UNAUTHENTICATED"


class PermissionDeniedError(AppError):
    default_code = "FORBIDDEN"


class NotFoundError(AppError):
    default_code = "NOT_FOUND"


class ConflictError(AppError):
    default_code = "CONFLICT"


class RateLimitError(AppError):
    default_code = "RATE_LIMITED"


class DependencyUnavailableError(AppError):
    default_code = "SERVICE_UNAVAILABLE"
