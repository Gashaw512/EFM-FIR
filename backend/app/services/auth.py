from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.security import DUMMY_HASH, verify_password
from app.models import AppUser, RevokedToken
from app.services.audit import record_audit


def authenticate(db: Session, username: str, password: str) -> AppUser | None:
    """Returns the user only for a correct password on an active account. Failures are indistinguishable to the caller."""
    uname = username.strip().lower()
    user = db.scalar(select(AppUser).where(AppUser.username == uname))
    if user is None or user.password_hash is None:
        verify_password(password, DUMMY_HASH)  # equalize timing
        record_audit(db, user_id=None, action="LOGIN_FAILED", record_type="auth", details="Unknown user")
        return None
    if not verify_password(password, user.password_hash):
        record_audit(db, user_id=user.id, action="LOGIN_FAILED", record_type="auth", record_ref=user.username, details="Bad credentials")
        return None
    if not user.is_active:
        record_audit(db, user_id=user.id, action="LOGIN_REJECTED", record_type="auth", record_ref=user.username, details="Inactive account")
        return None
    user.last_login_at = datetime.now(UTC)
    record_audit(db, user_id=user.id, action="LOGIN", record_type="auth", record_ref=user.username)
    return user


def revoke_token(db: Session, jti: str, expires_at: datetime, user_id) -> None:
    now = datetime.now(UTC)
    db.execute(delete(RevokedToken).where(RevokedToken.expires_at < now))  # purge expired entries
    if db.get(RevokedToken, jti) is None:
        db.add(RevokedToken(jti=jti, expires_at=expires_at))
    record_audit(db, user_id=user_id, action="LOGOUT", record_type="auth")
