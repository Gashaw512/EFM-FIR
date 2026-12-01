import json
from types import SimpleNamespace

import pytest
from pydantic import SecretStr, ValidationError

from app.api.intelligence import router, update_email_delivery
from app.models import SystemSetting
from app.schemas.email_delivery import EmailDeliveryConfigUpdate
from app.services import email_delivery


class FakeDb:
    def __init__(self):
        self.row = None
        self.added = []
        self.committed = False

    def get(self, model, key):
        assert model is SystemSetting
        return self.row if self.row and self.row.key == key else None

    def add(self, value):
        self.added.append(value)
        self.row = value

    def commit(self):
        self.committed = True

    def rollback(self):
        pass


def valid_config(**updates):
    values = {"sender_email": "efm@example.org", "sender_name": "EFM-FIR", "smtp_host": "mail.example.org",
        "smtp_port": 587, "transport_security": "starttls", "authentication_required": True,
        "auth_method": "basic", "smtp_username": "service@example.org", "enabled": False}
    values.update(updates)
    return values


def test_email_settings_require_tls_and_consistent_authentication_fields():
    with pytest.raises(ValidationError):
        EmailDeliveryConfigUpdate(**valid_config(transport_security="plain"))
    with pytest.raises(ValidationError):
        EmailDeliveryConfigUpdate(**valid_config(authentication_required=False))
    with pytest.raises(ValidationError):
        EmailDeliveryConfigUpdate(**valid_config(authentication_required=True, auth_method="none"))
    assert EmailDeliveryConfigUpdate(**valid_config(authentication_required=False, auth_method="none")).auth_method == "none"


def test_saved_configuration_contains_only_non_secret_settings():
    db = FakeDb()
    email_delivery.save_config(db, {**valid_config(), "smtp_password": "must-not-persist", "unexpected": "ignored"})
    saved = json.loads(db.row.value)
    assert "smtp_password" not in saved
    assert "unexpected" not in saved
    assert saved["smtp_host"] == "mail.example.org"


def test_email_status_never_returns_server_secret(monkeypatch):
    db = FakeDb()
    email_delivery.save_config(db, valid_config())
    monkeypatch.setattr(email_delivery, "get_settings", lambda: SimpleNamespace(
        business_timezone="UTC", smtp_password=SecretStr("private-value"), smtp_oauth_access_token=None))
    result = email_delivery.status(db)
    assert result["credential_configured"] is True
    assert "private-value" not in json.dumps(result)
    assert "smtp_password" not in result["settings"]


def test_connection_test_uses_starttls_before_password_authentication(monkeypatch):
    db = FakeDb()
    email_delivery.save_config(db, valid_config())
    monkeypatch.setattr(email_delivery, "get_settings", lambda: SimpleNamespace(
        business_timezone="UTC", smtp_password=SecretStr("private-value"), smtp_oauth_access_token=None, smtp_timeout_seconds=3))
    calls = []

    class FakeSmtp:
        def __init__(self, host, port, timeout): calls.append(("connect", host, port, timeout))
        def ehlo(self): calls.append(("ehlo",))
        def starttls(self, context): calls.append(("starttls", context.check_hostname))
        def login(self, username, password): calls.append(("login", username, password))
        def quit(self): calls.append(("quit",))
        def close(self): pass

    monkeypatch.setattr(email_delivery.smtplib, "SMTP", FakeSmtp)
    result = email_delivery.test_connection(db)
    assert result["state"] == "available"
    assert [call[0] for call in calls] == ["connect", "ehlo", "starttls", "ehlo", "login", "quit"]
    assert calls[4][2] == "private-value"


def test_approved_unauthenticated_relay_does_not_require_a_secret(monkeypatch):
    db = FakeDb()
    email_delivery.save_config(db, valid_config(authentication_required=False, auth_method="none", smtp_username=None))
    monkeypatch.setattr(email_delivery, "get_settings", lambda: SimpleNamespace(
        business_timezone="UTC", smtp_password=None, smtp_oauth_access_token=None, smtp_timeout_seconds=3))
    calls = []

    class FakeSmtp:
        def __init__(self, *args, **kwargs): pass
        def ehlo(self): calls.append("ehlo")
        def starttls(self, context): calls.append("starttls")
        def quit(self): calls.append("quit")
        def close(self): pass

    monkeypatch.setattr(email_delivery.smtplib, "SMTP", FakeSmtp)
    assert email_delivery.test_connection(db)["state"] == "available"
    assert "starttls" in calls and "login" not in calls


def test_test_email_is_explicit_non_confidential_and_requires_enablement(monkeypatch):
    db = FakeDb()
    config = valid_config(enabled=False)
    email_delivery.save_config(db, config)
    with pytest.raises(RuntimeError, match="Email delivery is disabled"):
        email_delivery.send_test_email(db, "operator@example.org")

    config["enabled"] = True
    email_delivery.save_config(db, config)
    monkeypatch.setattr(email_delivery, "get_settings", lambda: SimpleNamespace(
        business_timezone="UTC", smtp_password=SecretStr("private-value"), smtp_oauth_access_token=None, smtp_timeout_seconds=3))
    with pytest.raises(ValueError, match="valid test recipient"):
        email_delivery.send_test_email(db, "not-an-address")
    sent = []

    class FakeSmtp:
        def send_message(self, message): sent.append(message)
        def quit(self): pass
        def close(self): pass

    monkeypatch.setattr(email_delivery, "_connect_and_authenticate", lambda _config: FakeSmtp())
    result = email_delivery.send_test_email(db, "operator@example.org")
    assert result["state"] == "sent"
    assert sent[0]["To"] == "operator@example.org"
    body = sent[0].get_content()
    assert "incident" not in body.casefold() or "no incident" in body.casefold()
    assert "private-value" not in body


def test_notification_email_uses_existing_tls_transport_and_plain_text(monkeypatch):
    db = FakeDb()
    email_delivery.save_config(db, valid_config(enabled=True))
    monkeypatch.setattr(email_delivery, "get_settings", lambda: SimpleNamespace(
        business_timezone="UTC", smtp_password=SecretStr("server-secret"), smtp_oauth_access_token=None, smtp_timeout_seconds=3))
    sent = []

    class FakeSmtp:
        def send_message(self, message): sent.append(message)
        def quit(self): pass
        def close(self): pass

    monkeypatch.setattr(email_delivery, "_connect_and_authenticate", lambda _config: FakeSmtp())
    email_delivery.send_notification_email(db, "staff@example.org", "EFM-FIR: Request assigned", "Request reference: REQ-1")
    assert sent[0]["To"] == "staff@example.org"
    assert sent[0].get_content_type() == "text/plain"
    assert "REQ-1" in sent[0].get_content()
    assert "server-secret" not in sent[0].get_content()
    with pytest.raises(email_delivery.PermanentEmailDeliveryError):
        email_delivery.send_notification_email(db, "invalid", "subject", "body")


def test_email_administration_routes_have_existing_system_admin_permission_guard():
    email_routes = [route for route in router.routes if getattr(route, "path", "").startswith("/intelligence/email-delivery")]
    assert len(email_routes) == 4
    for route in email_routes:
        guarded = []
        for dependency in route.dependant.dependencies:
            checker = dependency.call
            if getattr(checker, "__name__", "") == "checker":
                guarded.extend(cell.cell_contents for cell in checker.__closure__ or ())
        assert "system.health.manage" in guarded


def test_configuration_change_is_audited_without_credentials(monkeypatch):
    db = FakeDb()
    events = []
    monkeypatch.setattr("app.api.intelligence.record_audit", lambda _db, **event: events.append(event))
    response = update_email_delivery(EmailDeliveryConfigUpdate(**valid_config()),
        ctx=SimpleNamespace(user=SimpleNamespace(id="synthetic-admin")), db=db)
    assert db.committed is True
    assert events[0]["action"] == "EMAIL_DELIVERY_CONFIGURATION_CHANGED"
    assert "smtp_password" not in json.dumps(events)
    assert response["credential_configured"] is False
