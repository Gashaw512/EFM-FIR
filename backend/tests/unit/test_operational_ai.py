import json
from types import SimpleNamespace

import pytest

from app.models import SystemSetting
from app.services import operational_ai as service


class Session:
    def __init__(self, config=None):
        self.row = SystemSetting(key=service.SETTING_KEY, value=json.dumps(config), description="test") if config else None
        self.added = []

    def get(self, model, key):
        assert model is SystemSetting
        assert key == service.SETTING_KEY
        return self.row

    def add(self, row):
        self.added.append(row)
        self.row = row

    def commit(self):
        pass


def configured(**updates):
    result = {**service._default_config(), "enabled": True, "model": "approved-local-model", "service_address": "http://localhost:11434", "connection_state": "connected"}
    result.update(updates)
    return result


@pytest.mark.parametrize("address", ["https://example.com", "http://example.com", "http://localhost:11434/api", "http://user:secret@localhost:11434", "http://127.0.0.1:11434?token=x"])
def test_model_service_address_must_be_loopback_and_have_no_credentials_or_path(address):
    assert not service.loopback_address(address)


def test_model_configuration_accepts_only_supported_local_provider():
    with pytest.raises(ValueError, match="only supported"):
        service.validate_config({**configured(), "provider": "openai"})


def test_public_status_does_not_reflect_unsafe_saved_address_or_error():
    db = Session(configured(service_address="http://user:secret@localhost:11434", last_error="password=secret"))
    status = service.public_status(db)
    assert status["configured"] is False
    assert status["service_address"] is None
    assert status["last_error"] is None
    assert "secret" not in str(status)


def test_model_health_check_uses_selected_local_model_and_persists_connection(monkeypatch):
    db = Session(configured(enabled=False, connection_state="not_tested"))
    health = SimpleNamespace(endpoint_available=True, model_available=True)
    provider = SimpleNamespace(health=lambda: health)
    monkeypatch.setattr(service, "provider_for", lambda _settings, _open: provider)
    result = service.test_connection(db)
    assert result["state"] == "connected"
    assert service.load_config(db)["connection_state"] == "connected"
    assert service.public_status(db)["effective_state"] == "disabled"


def test_low_memory_blocks_model_explanation_before_provider_call(monkeypatch):
    db = Session(configured())
    monkeypatch.setattr(service, "available_memory_bytes", lambda: service.MIN_FREE_MEMORY_BYTES - 1)
    monkeypatch.setattr(service, "provider_for", lambda *_: pytest.fail("provider must not be called"))
    result = service.explanation(db, question="summarize", operational_result={"answer_kind": "analytics"})
    assert result["state"] == "blocked_memory"
    assert result["used"] is False


def test_disabled_operational_model_keeps_deterministic_answer(monkeypatch):
    db = Session(configured(enabled=False))
    monkeypatch.setattr(service, "provider_for", lambda *_: pytest.fail("disabled model must not be called"))
    result = service.explanation(db, question="How many?", operational_result={"answer_kind": "analytics"})
    assert result["state"] == "disabled"
    assert result["used"] is False
    assert "deterministic" in result["message"]


def test_explanation_receives_only_validated_aggregate_and_rejects_model_figures(monkeypatch):
    db = Session(configured())
    monkeypatch.setattr(service, "available_memory_bytes", lambda: service.MIN_FREE_MEMORY_BYTES)
    class Settings:
        def model_copy(self, update):
            return self
    monkeypatch.setattr(service, "_provider_settings", lambda *_: Settings())
    calls = []

    class Provider:
        def chat_result(self, messages):
            calls.extend(messages)
            return SimpleNamespace(status="provider_response", content="The total is 42 ETB.")

    monkeypatch.setattr(service, "provider_for", lambda *_: Provider())
    result = service.explanation(db, question="My private account 123?", operational_result={
        "answer_kind": "analytics", "answer": "Two incidents matched.", "results": {"count": 2},
        "reporting_period": {"from": "2026-01-01", "to": "2026-01-31"}, "calculation": "Counted authorized incidents",
    })
    assert result["used"] is False
    assert result["state"] == "invalid_model_output"
    assert "123" not in str(calls)
    assert "My private account" not in str(calls)


def test_non_analytical_response_does_not_call_model(monkeypatch):
    db = Session(configured())
    monkeypatch.setattr(service, "available_memory_bytes", lambda: service.MIN_FREE_MEMORY_BYTES)
    monkeypatch.setattr(service, "provider_for", lambda *_: pytest.fail("model must not receive unsupported request"))
    result = service.explanation(db, question="unsupported", operational_result={"answer_kind": "unsupported"})
    assert result["state"] == "model_not_needed"
    assert result["used"] is False


def test_admin_save_persists_only_non_secret_operational_model_settings(monkeypatch):
    from app.api import intelligence as api
    from app.schemas.operational_intelligence import OperationalAiConfigUpdate

    db = Session()
    monkeypatch.setattr(api, "record_audit", lambda *_args, **_kwargs: None)
    result = api.update_operational_ai_model(
        OperationalAiConfigUpdate(enabled=False, provider="ollama", model="local-model", service_address="http://localhost:11434", response_timeout_seconds=30, max_response_tokens=300),
        SimpleNamespace(user=SimpleNamespace(id="admin-test-id")), db,
    )
    assert result["configured"] is True
    assert result["enabled"] is False
    assert "password" not in str(db.row.value).casefold()


def test_admin_cannot_enable_model_below_memory_threshold(monkeypatch):
    from app.api import intelligence as api
    from app.schemas.operational_intelligence import OperationalAiConfigUpdate
    from fastapi import HTTPException

    before = configured(enabled=False)
    db = Session(before)
    monkeypatch.setattr(api, "available_memory_bytes", lambda: service.MIN_FREE_MEMORY_BYTES - 1)
    with pytest.raises(HTTPException) as caught:
        api.update_operational_ai_model(
            OperationalAiConfigUpdate(enabled=True, provider="ollama", model=before["model"], service_address=before["service_address"], response_timeout_seconds=30, max_response_tokens=300),
            SimpleNamespace(user=SimpleNamespace(id="admin-test-id")), db,
        )
    assert caught.value.status_code == 409
    assert service.load_config(db)["enabled"] is False
