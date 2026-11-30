from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context
from app.core.config import get_settings
from app.core.security import create_access_token
from app.db.session import get_db
from app.schemas.auth import CurrentUser, LoginRequest, TokenResponse
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = auth_service.authenticate(db, body.username, body.password)
    db.commit()  # persists the audit entry and last_login_at, including for failures
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid username or password", headers={"WWW-Authenticate": "Bearer"})
    token, _jti, _exp = create_access_token(user.id)
    return TokenResponse(access_token=token, expires_in=get_settings().access_token_expire_minutes * 60)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> None:
    auth_service.revoke_token(db, ctx.jti, ctx.token_expires_at, ctx.user.id)
    db.commit()


@router.get("/me", response_model=CurrentUser)
def me(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> CurrentUser:
    from app.services.users import to_out, _load

    out = to_out(_load(db, ctx.user.id), db)
    return CurrentUser(
        id=out.id, username=out.username, full_name=out.full_name, email=out.email,
        roles=out.roles, user_category=out.user_category, permissions=sorted(ctx.permissions),
    )
