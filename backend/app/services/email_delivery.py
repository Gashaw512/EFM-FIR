"""Administrator-configured, TLS-only SMTP delivery for explicit test actions."""
from __future__ import annotations

import base64
import json
import logging
import re
import smtplib
import ssl
from datetime import datetime
from email.message import EmailMessage
from email.utils import formataddr, parseaddr
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import SystemSetting

SETTING_KEY = "email_delivery_settings"
_LOGGER = logging.getLogger(__name__)
_HOST_PATTERN = re.compile(r"^(?=.{1,253}$)[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?$|^localhost$")
_EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}$")


class PermanentEmailDeliveryError(ValueError):
    """An unchanged recipient/message rejection is not eligible for retry."""


def _now() -> datetime:
    return datetime.now(ZoneInfo(get_settings().business_timezone))


def _default() -> dict[str, Any]:
    return {"sender_email": "", "sender_name": "EFM-FIR", "smtp_host": "", "smtp_port": 587,
            "transport_security": "starttls", "authentication_required": True, "auth_method": "basic",
            "smtp_username": None, "enabled": False, "connection_state": "unconfigured",
            "last_successful_test": None}


def load_config(db: Session) -> dict[str, Any]:
    row = db.get(SystemSetting, SETTING_KEY)
    if row is None:
        return _default()
    try:
        loaded = json.loads(row.value)
    except (TypeError, json.JSONDecodeError):
        return _default()
    if not isinstance(loaded, dict):
        return _default()
    value = _default()
    value.update({key: loaded[key] for key in value if key in loaded})
    return value


def save_config(db: Session, value: dict[str, Any]) -> None:
    # This whitelist prevents secrets or arbitrary keys being persisted.
    allowed = {key: value[key] for key in _default() if key in value}
    row = db.get(SystemSetting, SETTING_KEY)
    encoded = json.dumps(allowed, separators=(",", ":"))
    if row is None:
        db.add(SystemSetting(key=SETTING_KEY, value=encoded, description="Non-secret outbound email configuration"))
    else:
        row.value = encoded


def _credential_configured(config: dict[str, Any]) -> bool:
    if not config["authentication_required"]:
        return False
    settings = get_settings()
    secret = settings.smtp_password if config["auth_method"] == "basic" else settings.smtp_oauth_access_token
    return bool(secret and secret.get_secret_value().strip())


def status(db: Session) -> dict[str, Any]:
    config = load_config(db)
    if not config["smtp_host"] or not config["sender_email"]:
        state = "unconfigured"
    elif not config["enabled"]:
        state = "disabled"
    else:
        state = config["connection_state"]
    safe = {key: config[key] for key in _default() if key not in {"connection_state", "last_successful_test"}}
    return {"settings": safe if config["smtp_host"] else None,
            "credential_configured": _credential_configured(config),
            "credential_source": "SMTP_PASSWORD or SMTP_OAUTH_ACCESS_TOKEN environment variable; secret value is never stored or returned",
            "connection_state": state, "last_successful_test": config["last_successful_test"]}


def validate_config(config: dict[str, Any]) -> None:
    sender = parseaddr(config["sender_email"])[1]
    if sender != config["sender_email"] or not _EMAIL_PATTERN.fullmatch(sender) or any(ch in sender for ch in "\r\n"):
        raise ValueError("Enter a valid sender email address.")
    if any(ch in config["sender_name"] for ch in "\r\n"):
        raise ValueError("Sender name contains an invalid line break.")
    host = config["smtp_host"]
    if not _HOST_PATTERN.fullmatch(host) or ".." in host:
        raise ValueError("Enter a valid SMTP hostname.")
    if not 1 <= int(config["smtp_port"]) <= 65535:
        raise ValueError("Enter a valid SMTP port.")
    if config["transport_security"] not in {"starttls", "smtps"}:
        raise ValueError("A TLS transport is required.")
    if config["authentication_required"]:
        if config["auth_method"] not in {"basic", "oauth2"} or not config["smtp_username"]:
            raise ValueError("Authenticated SMTP requires a username and an approved authentication method.")
    elif config["auth_method"] != "none":
        raise ValueError("Select no authentication when the relay does not require authentication.")


def _validate(config: dict[str, Any], *, require_enabled: bool) -> None:
    validate_config(config)
    if require_enabled and not config["enabled"]:
        raise RuntimeError("Email delivery is disabled. Enable it before sending a test email.")
    if config["authentication_required"] and not _credential_configured(config):
        env_name = "SMTP_PASSWORD" if config["auth_method"] == "basic" else "SMTP_OAUTH_ACCESS_TOKEN"
        raise RuntimeError(f"The required server-side {env_name} is not configured.")


def _connect_and_authenticate(config: dict[str, Any]):
    settings = get_settings()
    context = ssl.create_default_context()
    timeout = settings.smtp_timeout_seconds
    if config["transport_security"] == "smtps":
        client = smtplib.SMTP_SSL(config["smtp_host"], int(config["smtp_port"]), timeout=timeout, context=context)
        client.ehlo()
    else:
        client = smtplib.SMTP(config["smtp_host"], int(config["smtp_port"]), timeout=timeout)
        client.ehlo()
        client.starttls(context=context)
        client.ehlo()
    if config["authentication_required"]:
        username = config["smtp_username"]
        if config["auth_method"] == "basic":
            client.login(username, settings.smtp_password.get_secret_value())
        else:
            token = settings.smtp_oauth_access_token.get_secret_value()
            payload = f"user={username}\x01auth=Bearer {token}\x01\x01".encode("utf-8")
            code, _response = client.docmd("AUTH", "XOAUTH2 " + base64.b64encode(payload).decode("ascii"))
            if code != 235:
                raise RuntimeError("The SMTP OAuth2 authentication was rejected.")
    return client


def _safe_failure(exc: Exception) -> RuntimeError:
    _LOGGER.warning("Outbound email operation failed (exception_type=%s)", type(exc).__name__)
    return RuntimeError("The mail server connection or authentication failed. Verify the approved IT configuration and server-side credential.")


def test_connection(db: Session) -> dict[str, Any]:
    config = load_config(db)
    _validate(config, require_enabled=False)
    client = None
    try:
        client = _connect_and_authenticate(config)
        return {"state": "available", "checked_at": _now(), "message": "Secure connection and configured authentication succeeded."}
    except Exception as exc:
        raise _safe_failure(exc) from None
    finally:
        if client:
            try:
                client.quit()
            except Exception:
                client.close()


def send_test_email(db: Session, recipient: str) -> dict[str, Any]:
    config = load_config(db)
    _validate(config, require_enabled=True)
    parsed = parseaddr(recipient)[1]
    if parsed != recipient or not _EMAIL_PATTERN.fullmatch(parsed) or any(ch in recipient for ch in "\r\n"):
        raise ValueError("Enter a valid test recipient email address.")
    message = EmailMessage()
    message["From"] = formataddr((config["sender_name"], config["sender_email"]))
    message["To"] = recipient
    message["Subject"] = "EFM-FIR email delivery test"
    message.set_content("This is an administrator-requested EFM-FIR email delivery test. It contains no incident or customer information.")
    client = None
    try:
        client = _connect_and_authenticate(config)
        client.send_message(message)
        return {"state": "sent", "checked_at": _now(), "message": "The test email was accepted by the configured mail server."}
    except Exception as exc:
        raise _safe_failure(exc) from None
    finally:
        if client:
            try:
                client.quit()
            except Exception:
                client.close()


def send_notification_email(db: Session, recipient: str, subject: str, body: str) -> None:
    """Send a bounded plain-text notification using the configured TLS transport."""
    config = load_config(db)
    _validate(config, require_enabled=True)
    if not _EMAIL_PATTERN.fullmatch(recipient) or any(ch in recipient for ch in "\r\n"):
        raise PermanentEmailDeliveryError("Notification recipient address is invalid.")
    if not subject or len(subject) > 180 or any(ch in subject for ch in "\r\n"):
        raise ValueError("Notification subject is invalid.")
    if not body or len(body) > 5000:
        raise ValueError("Notification message is invalid.")
    message = EmailMessage()
    message["From"] = formataddr((config["sender_name"], config["sender_email"]))
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    # Release the settings read transaction before doing network I/O.
    db.rollback()
    client = None
    try:
        client = _connect_and_authenticate(config)
        client.send_message(message)
    except smtplib.SMTPRecipientsRefused:
        raise PermanentEmailDeliveryError("The mail server rejected the notification recipient.") from None
    except Exception as exc:
        raise _safe_failure(exc) from None
    finally:
        if client:
            try:
                client.quit()
            except Exception:
                client.close()
