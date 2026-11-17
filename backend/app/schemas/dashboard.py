import uuid
from datetime import date

from pydantic import BaseModel


class CurrencyTotals(BaseModel):
    currency: str | None
    total_financial_exposure: str | None
    financial_loss: str | None
    amount_recovered: str | None
    outstanding_loss: str | None
    recovery_rate: str | None
    incomplete_amount_records: int = 0


class DashboardSummary(BaseModel):
    total_incidents: int
    submitted_incidents: int
    under_review_incidents: int
    under_investigation_incidents: int
    closed_incidents: int
    confirmed_incidents: int
    new_incidents: int
    open_incidents: int
    pending_approval_incidents: int
    rejected_incidents: int
    high_critical_incidents: int
    awaiting_review_incidents: int
    requiring_follow_up_incidents: int
    total_linked_victims: int
    affected_branches: int
    financial_totals_by_currency: list[CurrencyTotals]


class CountPoint(BaseModel):
    label: str
    count: int


class DashboardCharts(BaseModel):
    monthly: list[CountPoint]
    by_fraud_type: list[CountPoint]
    by_fraud_subtype: list[CountPoint]
    by_severity: list[CountPoint]
    by_status: list[CountPoint]
    by_source: list[CountPoint]
    by_channel: list[CountPoint]
    by_branch: list[CountPoint]
    monthly_financial_loss_by_currency: list["MonthlyFinancialPoint"]
    monthly_recovery_by_currency: list["MonthlyRecoveryPoint"]


class MonthlyFinancialPoint(BaseModel):
    month: str
    currency: str | None
    financial_loss: str | None


class MonthlyRecoveryPoint(BaseModel):
    month: str
    currency: str | None
    amount_recovered: str | None


class RecentIncident(BaseModel):
    id: uuid.UUID
    incident_ref: str
    date_detected: date | None
    fraud_type: str | None
    brief_description: str | None
    financial_loss: str | None
    currency: str | None
    status: str | None
    registered_by: str


class RecentIncidentPage(BaseModel):
    items: list[RecentIncident]
    total: int
    page: int
    page_size: int


class DashboardWorkQueues(BaseModel):
    high_critical: list[RecentIncident]
    awaiting_review: list[RecentIncident]
    requiring_follow_up: list[RecentIncident]
