from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class EmailDeliveryConfigUpdate(BaseModel):
    sender_email: str = Field(min_length=3, max_length=254)
    sender_name: str = Field(default="EFM-FIR", min_length=1, max_length=120)
    smtp_host: str = Field(min_length=1, max_length=253)
    smtp_port: int = Field(ge=1, le=65535)
    transport_security: Literal["starttls", "smtps"]
    authentication_required: bool
    auth_method: Literal["none", "basic", "oauth2"]
    smtp_username: str | None = Field(default=None, max_length=254)
    enabled: bool

    @field_validator("sender_email", "smtp_host")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("smtp_username")
    @classmethod
    def clean_username(cls, value: str | None) -> str | None:
        return value.strip() if value else None

    @model_validator(mode="after")
    def validate_authentication(self):
        if self.authentication_required and self.auth_method == "none":
            raise ValueError("Choose password or OAuth2 authentication when authentication is required.")
        if self.authentication_required and not self.smtp_username:
            raise ValueError("An SMTP username is required for authenticated delivery.")
        if not self.authentication_required and self.auth_method != "none":
            raise ValueError("Select no authentication when authentication is disabled.")
        return self


class EmailDeliveryStatus(BaseModel):
    settings: EmailDeliveryConfigUpdate | None
    credential_configured: bool
    credential_source: str
    connection_state: Literal["unconfigured", "disabled", "not_tested", "available", "unavailable"]
    last_successful_test: datetime | None


class TestEmailRequest(BaseModel):
    recipient: str = Field(min_length=3, max_length=254)

    @field_validator("recipient")
    @classmethod
    def strip_recipient(cls, value: str) -> str:
        return value.strip()


class EmailTestResult(BaseModel):
    state: Literal["available", "sent"]
    checked_at: datetime
    message: str
