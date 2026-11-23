"""Authenticated encryption and exact-match HMACs for sensitive identifiers."""
import base64
import hashlib
import hmac
import re

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings


class SensitiveDataProtectionError(RuntimeError):
    pass


def _key_material(value: str, label: str) -> bytes:
    normalized = value.strip().casefold()
    placeholder = normalized == "change_me" or normalized.startswith("replace_with_")
    if len(value.encode("utf-8")) < 32 or placeholder:
        env_name = "HMAC_LOOKUP_KEY" if label == "HMAC lookup key" else "FIELD_ENCRYPTION_KEY"
        raise SensitiveDataProtectionError(f"{env_name} must contain a non-placeholder secret of at least 32 UTF-8 bytes")
    return value.encode("utf-8")


def _fernet() -> Fernet:
    raw = _key_material(get_settings().field_encryption_key, "Field encryption key")
    derived = base64.urlsafe_b64encode(hashlib.sha256(raw).digest())
    return Fernet(derived)


def encrypt_field(value: str | None) -> bytes | None:
    if value is None:
        return None
    return _fernet().encrypt(value.encode("utf-8"))


def decrypt_field(value: bytes | None) -> str | None:
    if value is None:
        return None
    try:
        return _fernet().decrypt(value).decode("utf-8")
    except (InvalidToken, UnicodeDecodeError) as exc:
        raise SensitiveDataProtectionError("Sensitive field could not be decrypted") from exc


def normalize_identifier(kind: str, value: str) -> str:
    text = " ".join(value.strip().split())
    if kind.casefold() in {"telephone number", "phone", "telephone"}:
        prefix = "+" if text.startswith("+") else ""
        return prefix + re.sub(r"\D", "", text)
    if kind.casefold() in {"email address", "email"}:
        return text.casefold()
    if kind.casefold() in {"bank account", "beneficiary account", "account", "card reference"}:
        return re.sub(r"\s+", "", text).casefold()
    return text.casefold()


def lookup_hmac(kind: str, value: str) -> str:
    key = _key_material(get_settings().hmac_lookup_key, "HMAC lookup key")
    message = f"{kind.casefold()}:{normalize_identifier(kind, value)}".encode("utf-8")
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def mask_identifier(kind: str, value: str | None) -> str | None:
    if value is None:
        return None
    if kind.casefold() in {"full name", "alias", "address", "email address", "email"}:
        return "[restricted]"
    tail = re.sub(r"\s+", "", value)[-4:]
    return f"****{tail}" if tail else "[restricted]"
