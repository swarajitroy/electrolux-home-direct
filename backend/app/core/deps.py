"""Shared FastAPI dependencies: db, correlation id, current user, role guard."""
from __future__ import annotations

from collections.abc import Callable

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.context import new_correlation_id
from app.core.errors import AuthenticationError, PermissionDeniedError
from app.database import get_db
from app.models.platform import Session as UserSession
from app.models.user import User
from app.services.auth_service import AuthService

bearer_scheme = HTTPBearer(auto_error=False)


def get_correlation_id(request: Request) -> str:
    return getattr(request.state, "correlation_id", None) or new_correlation_id()


def get_auth_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> tuple[User, UserSession]:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("UNAUTHENTICATED", "Authentication required")
    return AuthService(db).authenticate(credentials.credentials)


def get_current_user(ctx: tuple[User, UserSession] = Depends(get_auth_context)) -> User:
    return ctx[0]


def require_roles(*roles: str) -> Callable[[User], User]:
    def _guard(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise PermissionDeniedError("FORBIDDEN", "Insufficient role")
        return user

    return _guard
