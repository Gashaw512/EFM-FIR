import uuid
from datetime import date

from pydantic import BaseModel


class CurrencyTotals(BaseModel):
    currency: str
    total_financial_exposure: str
    financial_loss: str
    amount_recovered: str
    outstanding_loss: str


class DashboardSummary(BaseModel):
    total_incidents: int
    submitted_incidents: int
    under_review_incidents: int
    under_investigation_incidents: int
    closed_incidents: int
    confirmed_incidents: int
    financial_totals_by_currency: list[CurrencyTotals]


class CountPoint(BaseModel):
    label: str
    count: int


class DashboardCharts(BaseModel):
    monthly: list[CountPoint]
    by_fraud_type: list[CountPoint]
    by_severity: list[CountPoint]
    by_status: list[CountPoint]
    by_source: list[CountPoint]


class RecentIncident(BaseModel):
    id: uuid.UUID
    incident_ref: str
    date_detected: date
    fraud_type: str
    brief_description: str
    financial_loss: str
    currency: str | None
    status: str
    registered_by: str


class RecentIncidentPage(BaseModel):
    items: list[RecentIncident]
    total: int
    page: int
    page_size: int
