from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class OperationalQuestion(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    conversation_id: str | None = Field(default=None, max_length=64)


class OperationalSourceUpdate(BaseModel):
    source_id: Literal["efm_fir_operational"] = "efm_fir_operational"
    enabled: bool
    enabled_capabilities: list[Literal[
        "incident_count", "status_distribution", "fraud_type_distribution", "fraud_subtype_distribution",
        "branch_distribution", "channel_distribution", "severity_distribution", "monthly_trend",
        "financial_totals_by_currency", "monthly_financial_by_currency", "coordination_workload",
        "overdue_coordination", "period_comparison",
    ]] = Field(max_length=20)


class OperationalSourceStatus(BaseModel):
    source_id: str
    name: str
    kind: str
    primary: bool
    active: bool
    enabled: bool
    connection: str
    credentials_exposed: Literal[False]
    capabilities: list[str]
    capability_labels: dict[str, str]
    capability_access: dict[str, str]
    supported_data_domains: list[str]
    enabled_capabilities: list[str]
    health_state: str
    last_successful_check: datetime | None


class OperationalAiConfigUpdate(BaseModel):
    enabled: bool
    understanding_enabled: bool = True
    explanations_enabled: bool = True
    provider: Literal["ollama"] = "ollama"
    model: str | None = Field(default=None, max_length=200)
    service_address: str | None = Field(default=None, max_length=240)
    response_timeout_seconds: int = Field(ge=1, le=90)
    max_response_tokens: int = Field(ge=64, le=1200)


class OperationalAiStatus(BaseModel):
    enabled: bool
    understanding_enabled: bool
    explanations_enabled: bool
    provider: Literal["ollama"]
    model: str | None
    service_address: str | None
    response_timeout_seconds: int
    max_response_tokens: int
    credential_configured: Literal[False]
    credential_mode: str
    configured: bool
    connection_state: Literal["not_configured", "not_tested", "connected", "model_unavailable", "unavailable"]
    effective_state: Literal["not_configured", "disabled", "blocked_memory", "needs_attention", "connected"]
    memory_preflight: Literal["passed", "blocked"]
    last_tested_at: datetime | None
    last_successful_test: datetime | None
    last_error: str | None


class OperationalAiTestResult(BaseModel):
    state: Literal["connected", "model_unavailable", "unavailable"]
    tested_at: datetime
    model_available: bool
    message: str | None = None

