from datetime import datetime
from typing import Any, Literal
import uuid

from pydantic import BaseModel


HealthStatus = Literal["passed", "warning", "failed", "unknown"]
OverallHealthStatus = Literal["Healthy", "Warning", "Critical", "Unknown"]
LogSource = Literal["backend", "nginx_error", "nginx_access", "postgresql"]
LogLevel = Literal["error", "warning", "info"]


class HealthCheckResult(BaseModel):
    name: str
    component: str
    status: HealthStatus
    actual: Any = None
    expected: str
    severity: str
    timestamp: datetime
    duration_ms: int = 0
    message: str
    recommended_action: str | None = None


class HealthLogEntry(BaseModel):
    source: LogSource
    timestamp: datetime
    level: LogLevel
    message: str


class SystemHealthReport(BaseModel):
    id: uuid.UUID
    initiated_by: str
    started_at: datetime
    completed_at: datetime
    duration_ms: int
    overall_status: OverallHealthStatus
    passed_count: int
    warning_count: int
    failed_count: int
    checks: list[HealthCheckResult]


class SystemHealthRunResult(SystemHealthReport):
    logs: list[HealthLogEntry]


class SystemHealthHistory(BaseModel):
    items: list[SystemHealthReport]
    total: int
    page: int
    page_size: int


class SystemHealthLogPage(BaseModel):
    run_id: uuid.UUID | None
    generated_at: datetime | None
    items: list[HealthLogEntry]
    total: int
    limit: int
