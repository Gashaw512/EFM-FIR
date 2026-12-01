"""Authentication and authorization dependencies. All access control is enforced here, server-side."""
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
import uuid

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import TokenError, decode_access_token
from app.db.session import get_db
from app.models import AppUser, RevokedToken
from app.services.rbac import category_for_user, permissions_for_user

_bearer = HTTPBearer(auto_error=False)


@dataclass
class AuthContext:
    user: AppUser
    permissions: set[str]
    jti: str
    token_expires_at: datetime
    user_category: str | None = None


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_auth_context(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> AuthContext:
    if creds is None or creds.scheme.lower() != "bearer":
        raise _unauthorized()
    try:
        claims = decode_access_token(creds.credentials)
        user_id = uuid.UUID(claims["sub"])
    except (TokenError, ValueError):
        raise _unauthorized() from None
    if db.get(RevokedToken, claims["jti"]) is not None:
        raise _unauthorized()
    user = db.get(AppUser, user_id)
    if user is None or not user.is_active:
        raise _unauthorized()
    return AuthContext(
        user=user,
        permissions=permissions_for_user(db, user.id),
        user_category=category_for_user(db, user.id),
        jti=claims["jti"],
        token_expires_at=datetime.fromtimestamp(claims["exp"], UTC),
    )


def require_permission(code: str) -> Callable[[AuthContext], AuthContext]:
    """Dependency factory: 401 if unauthenticated, 403 if the user lacks the permission."""

    def checker(ctx: AuthContext = Depends(get_auth_context)) -> AuthContext:
        if code not in ctx.permissions:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have permission to perform this action")
        return ctx

    return checker


def require_any_permission(*codes: str) -> Callable[[AuthContext], AuthContext]:
    """Dependency factory for endpoints accessible through one of several explicit grants."""

    def checker(ctx: AuthContext = Depends(get_auth_context)) -> AuthContext:
        if not ctx.permissions.intersection(codes):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have permission to perform this action")
        return ctx

    return checker
