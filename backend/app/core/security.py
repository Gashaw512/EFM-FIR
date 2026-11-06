"""Password hashing (Argon2id) and JWT helpers."""
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import get_settings

# argon2-cffi's PasswordHasher defaults to Argon2id.
_hasher = PasswordHasher()
_ALLOWED_ALGORITHMS = {"HS256", "HS384", "HS512"}
_ISSUER = "efm-fir"
MIN_PASSWORD_LENGTH = 12


class TokenError(Exception):
    """Raised for any invalid, expired, or malformed token."""


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


# Used to keep login timing similar when a username does not exist.
DUMMY_HASH = hash_password("not-a-real-password-for-timing-only")


def validate_password_strength(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters long")
    if password.lower() == password or password.upper() == password or not any(c.isdigit() for c in password):
        raise ValueError("Password must contain upper-case and lower-case letters and at least one digit")


def _secret() -> str:
    settings = get_settings()
    if len(settings.jwt_secret) < 32:
        raise RuntimeError("JWT_SECRET must be set to a random value of at least 32 characters")
    if settings.jwt_algorithm not in _ALLOWED_ALGORITHMS:
        raise RuntimeError("JWT_ALGORITHM must be one of HS256, HS384, HS512")
    return settings.jwt_secret


def create_access_token(user_id: uuid.UUID, expires_delta: timedelta | None = None) -> tuple[str, str, datetime]:
    """Returns (token, jti, expires_at)."""
    settings = get_settings()
    now = datetime.now(UTC)
    expires_at = now + (expires_delta if expires_delta is not None else timedelta(minutes=settings.access_token_expire_minutes))
    jti = uuid.uuid4().hex
    payload = {"sub": str(user_id), "jti": jti, "iat": now, "exp": expires_at, "iss": _ISSUER}
    return jwt.encode(payload, _secret(), algorithm=settings.jwt_algorithm), jti, expires_at


def decode_access_token(token: str) -> dict:
    settings = get_settings()
    try:
        return jwt.decode(
            token,
            _secret(),
            algorithms=[settings.jwt_algorithm],
            issuer=_ISSUER,
            options={"require": ["exp", "iat", "sub", "jti", "iss"]},
        )
    except jwt.PyJWTError as exc:
        raise TokenError("Invalid or expired token") from exc
