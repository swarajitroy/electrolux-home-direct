from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.core.deps import get_auth_context, get_correlation_id, get_current_user
from app.core.errors import RateLimitError
from app.core.ratelimit import login_limiter
from app.database import get_db
from app.models.platform import Session as UserSession
from app.models.user import User
from app.schemas.auth import LoginRequest, TokenOut, UserOut
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenOut)
def login(
    body: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    correlation_id: str = Depends(get_correlation_id),
) -> TokenOut:
    ip = request.client.host if request.client else "unknown"
    if settings.LOGIN_RATE_LIMIT_ENABLED:
        allowed, retry_after = login_limiter.hit(
            f"login:{ip}", settings.LOGIN_RATE_LIMIT_ATTEMPTS, settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS
        )
        if not allowed:
            raise RateLimitError("RATE_LIMITED", "Too many login attempts", headers={"Retry-After": str(retry_after)})
    token, session, user = AuthService(db).login(body.email, body.password, correlation_id, ip)
    return TokenOut(access_token=token, expires_at=session.expires_at, user=UserOut.model_validate(user))


@router.post("/logout", status_code=204)
def logout(
    ctx: tuple[User, UserSession] = Depends(get_auth_context),
    db: Session = Depends(get_db),
    correlation_id: str = Depends(get_correlation_id),
) -> None:
    AuthService(db).logout(ctx[1], ctx[0], correlation_id)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(user)
