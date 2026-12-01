from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables / .env.

    No secrets have defaults that would be safe to run with in production;
    required values must be supplied by the environment.
    """

    # Resolve the backend environment file from this module's location, not
    # from the caller's working directory. Uvicorn may be launched from either
    # the repository root or backend/; process environment variables still win.
    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parents[2] / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "EFM-FIR"
    app_env: str = "development"
    efm_demo_mode: bool = False

    database_url: str = Field(..., description="SQLAlchemy URL, e.g. postgresql+psycopg://user:pw@host/db")

    jwt_secret: str = ""
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    field_encryption_key: str = ""
    hmac_lookup_key: str = ""

    incident_id_prefix: str = "EFM-FRD"
    incident_id_seq_digits: int = 6

    cors_origins: str = "http://localhost:5173"

    # Optional local-only language model. Deterministic analytics remain authoritative.
    ai_enabled: bool = False
    ai_provider: str = "ollama"
    ai_model: str = "qwen3.5:0.8b"
    ai_base_url: str = "http://127.0.0.1:11434"
    ai_timeout: int = Field(default=20, ge=1, le=90)
    ai_max_output_tokens: int = Field(default=400, ge=64, le=1200)
    ai_runtime_state_path: Path = Field(default_factory=lambda: Path.home() / ".local" / "state" / "efm-fir" / "ai-runtime.json")
    business_timezone: str = "Africa/Addis_Ababa"

    # Evidence files are stored privately outside the frontend document root.
    # Operators may set EVIDENCE_STORAGE_PATH to an approved persistent volume.
    evidence_storage_path: Path = Field(default_factory=lambda: Path.home() / ".local" / "share" / "efm-fir" / "evidence")
    evidence_max_upload_bytes: int = Field(default=10_485_760, ge=1_048_576, le=52_428_800)
    evidence_scanner_path: str = ""

    # Outbound mail secrets are injected by deployment configuration only.
    # Non-secret SMTP host/sender settings are stored in SystemSetting.
    smtp_password: SecretStr | None = None
    smtp_oauth_access_token: SecretStr | None = None
    smtp_timeout_seconds: int = Field(default=8, ge=2, le=30)
    notification_worker_enabled: bool = False
    notification_poll_seconds: int = Field(default=5, ge=2, le=60)
    notification_max_attempts: int = Field(default=5, ge=1, le=10)
    notification_retry_base_seconds: int = Field(default=30, ge=5, le=3600)
    notification_claim_timeout_seconds: int = Field(default=300, ge=30, le=3600)
    notification_db_statement_timeout_seconds: int = Field(default=5, ge=1, le=30)

    @field_validator("business_timezone")
    @classmethod
    def validate_business_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError("BUSINESS_TIMEZONE must be a valid IANA timezone") from None
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]


def validate_sensitive_data_keys(settings: Settings | None = None) -> None:
    """Fail startup clearly when protected identifiers cannot be stored/looked up."""
    config = settings or get_settings()
    invalid = []
    for field_name, env_name in (
        ("field_encryption_key", "FIELD_ENCRYPTION_KEY"),
        ("hmac_lookup_key", "HMAC_LOOKUP_KEY"),
    ):
        value = getattr(config, field_name)
        normalized = value.strip().casefold()
        placeholder = normalized == "change_me" or normalized.startswith("replace_with_")
        if len(value.encode("utf-8")) < 32 or placeholder:
            invalid.append(env_name)
    if invalid:
        names = " and ".join(invalid)
        raise RuntimeError(
            f"Invalid sensitive-data configuration: {names} must each contain a non-placeholder "
            "secret of at least 32 UTF-8 bytes. Secret values are not shown."
        )


def validate_demo_database_scope(settings: Settings | None = None) -> None:
    """When demo mode is enabled, fail closed unless using its dedicated loopback DB."""
    config = settings or get_settings()
    if not config.efm_demo_mode:
        return
    from sqlalchemy.engine import make_url

    try:
        url = make_url(config.database_url)
    except Exception as exc:
        raise RuntimeError("EFM_DEMO_MODE requires a valid local demo DATABASE_URL") from exc
    if url.drivername != "postgresql+psycopg" or url.host not in {"127.0.0.1", "localhost", "::1"} or url.database != "efm_fir_demo":
        raise RuntimeError("EFM_DEMO_MODE only permits PostgreSQL database efm_fir_demo on loopback")


def require_demo_database_scope(settings: Settings | None = None) -> None:
    """Fail closed for scripts that must never run outside explicit demo mode."""
    config = settings or get_settings()
    if not config.efm_demo_mode:
        raise RuntimeError("EFM_DEMO_MODE must be true for this synthetic demonstration operation")
    validate_demo_database_scope(config)
