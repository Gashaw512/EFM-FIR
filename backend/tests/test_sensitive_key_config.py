from app.core.config import Settings, get_settings, validate_sensitive_data_keys
from app.services.field_crypto import lookup_hmac


def _settings(*, encryption="E" * 48, hmac="H" * 48):
    return Settings(
        _env_file=None,
        database_url="postgresql+psycopg://synthetic:synthetic@localhost/synthetic",
        field_encryption_key=encryption,
        hmac_lookup_key=hmac,
    )


def test_startup_validation_rejects_missing_and_short_sensitive_keys_without_echoing_values():
    for settings, env_name in (
        (_settings(encryption=""), "FIELD_ENCRYPTION_KEY"),
        (_settings(hmac=""), "HMAC_LOOKUP_KEY"),
        (_settings(hmac="synthetic-short-key"), "HMAC_LOOKUP_KEY"),
        (_settings(hmac="REPLACE_WITH_A_RANDOM_SECRET_OF_AT_LEAST_32_BYTES"), "HMAC_LOOKUP_KEY"),
    ):
        try:
            validate_sensitive_data_keys(settings)
        except RuntimeError as exc:
            assert env_name in str(exc)
            assert "synthetic-short-key" not in str(exc)
            assert "HHHH" not in str(exc)
        else:
            raise AssertionError(f"Expected startup validation for {env_name}")


def test_valid_keys_pass_startup_validation_and_hmac_lookup():
    settings = _settings()
    validate_sensitive_data_keys(settings)
    # Exercise the same lookup implementation used by victim duplicate checks.
    from app.services import field_crypto

    original = field_crypto.get_settings
    field_crypto.get_settings = lambda: settings
    try:
        first = lookup_hmac("Telephone Number", "+999 000 1234")
        second = lookup_hmac("Telephone Number", "+9990001234")
    finally:
        field_crypto.get_settings = original
    assert first == second
    assert len(first) == 64


def test_settings_are_reloaded_after_process_restart_or_cache_clear(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://synthetic:synthetic@localhost/synthetic")
    monkeypatch.setenv("FIELD_ENCRYPTION_KEY", "E" * 48)
    monkeypatch.setenv("HMAC_LOOKUP_KEY", "H" * 48)
    get_settings.cache_clear()
    first = get_settings()
    validate_sensitive_data_keys(first)

    monkeypatch.setenv("HMAC_LOOKUP_KEY", "J" * 48)
    get_settings.cache_clear()  # A new process starts with a fresh Settings cache.
    restarted = get_settings()
    validate_sensitive_data_keys(restarted)
    assert restarted.hmac_lookup_key != first.hmac_lookup_key
    from app.services import field_crypto

    monkeypatch.setattr(field_crypto, "get_settings", lambda: first)
    previous_index = field_crypto.lookup_hmac("Customer Reference", "SYNTHETIC-REFERENCE-001")
    monkeypatch.setattr(field_crypto, "get_settings", lambda: restarted)
    new_index = field_crypto.lookup_hmac("Customer Reference", "SYNTHETIC-REFERENCE-001")
    assert new_index != previous_index
