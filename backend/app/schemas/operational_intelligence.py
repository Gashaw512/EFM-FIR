from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class OperationalQuestion(BaseModel):
    question: str = Field(min_length=1, max_length=500)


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
    supported_data_domains: list[str]
    enabled_capabilities: list[str]
    health_state: str
    last_successful_check: datetime | None
    synthetic_demonstration: dict

