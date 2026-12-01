"""Bounded, permission-scoped operational intelligence over existing EFM services.

No model-generated SQL is accepted here. This service routes a small, explicit
set of business intents to the existing SQLAlchemy dashboard and coordination
services, which calculate directly from the request-scoped application session.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.permissions import INCIDENT_OVERSIGHT_VIEW, INCIDENT_VIEW
from app.models import SystemSetting
from app.services import coordination, dashboard
from app.services.business_time import business_date

SOURCE_KEY = "efm_fir_operational"
SETTING_KEY = "intelligence_operational_source"
MAX_PERIOD_DAYS = 366 * 5
ALLOWED_CAPABILITIES = {
    "incident_count", "status_distribution", "fraud_type_distribution", "fraud_subtype_distribution",
    "branch_distribution", "channel_distribution", "severity_distribution", "monthly_trend",
    "financial_totals_by_currency", "monthly_financial_by_currency", "coordination_workload",
    "overdue_coordination", "period_comparison",
}
CAPABILITY_LABELS = {
    "incident_count": "Incident counts", "status_distribution": "Incidents by status",
    "fraud_type_distribution": "Incidents by Fraud Type", "fraud_subtype_distribution": "Incidents by Fraud Subtype",
    "branch_distribution": "Incidents by branch", "channel_distribution": "Incidents by reporting channel",
    "severity_distribution": "Incidents by severity", "monthly_trend": "Monthly incident trend",
    "financial_totals_by_currency": "Financial totals by original currency",
    "monthly_financial_by_currency": "Monthly loss or recovery by original currency",
    "coordination_workload": "Authorized coordination workload", "overdue_coordination": "Overdue coordination requests",
    "period_comparison": "Incident count period comparison",
}
CAPABILITY_ACCESS = {
    capability: "Incident view or administrator oversight" for capability in ALLOWED_CAPABILITIES
    if capability not in {"coordination_workload", "overdue_coordination"}
}
CAPABILITY_ACCESS.update({
    "coordination_workload": "Coordination request view; Department Users are limited to active department membership scope",
    "overdue_coordination": "Coordination request view; Department Users are limited to active department membership scope",
})


def _default_config() -> dict[str, Any]:
    # Activation is an administrator decision after the fixed application DB
    # session has passed its connectivity check.
    return {"enabled": False, "enabled_capabilities": sorted(ALLOWED_CAPABILITIES),
            "last_check_state": "not_tested", "last_successful_check": None}


def source_config(db: Session) -> dict[str, Any]:
    row = db.get(SystemSetting, SETTING_KEY)
    if row is None:
        return _default_config()
    try:
        value = json.loads(row.value)
    except (TypeError, json.JSONDecodeError):
        return _default_config()
    if not isinstance(value, dict):
        return _default_config()
    default = _default_config()
    default.update(value)
    requested = default.get("enabled_capabilities")
    default["enabled_capabilities"] = sorted(set(requested) & ALLOWED_CAPABILITIES) if isinstance(requested, list) else sorted(ALLOWED_CAPABILITIES)
    return default


def save_source_config(db: Session, value: dict[str, Any]) -> None:
    row = db.get(SystemSetting, SETTING_KEY)
    encoded = json.dumps(value, separators=(",", ":"))
    if row is None:
        db.add(SystemSetting(key=SETTING_KEY, value=encoded, description="EFM Intelligence operational source controls"))
    else:
        row.value = encoded


def source_summary(db: Session) -> dict[str, Any]:
    config = source_config(db)
    settings = get_settings()
    return {
        "source_id": SOURCE_KEY,
        "name": "EFM-FIR operational PostgreSQL",
        "kind": "application_database",
        "primary": True,
        "active": True,
        "enabled": bool(config["enabled"]),
        "connection": "Existing EFM-FIR SQLAlchemy session and typed application services",
        "credentials_exposed": False,
        "capabilities": sorted(ALLOWED_CAPABILITIES),
        "capability_labels": CAPABILITY_LABELS,
        "capability_access": CAPABILITY_ACCESS,
        "supported_data_domains": [
            "Incident counts and statuses", "Fraud Types and Subtypes", "Branch and reporting channel",
            "Severity and recorded financial fields by currency", "Permission-scoped coordination requests and responses",
        ],
        "enabled_capabilities": config["enabled_capabilities"],
        "health_state": config["last_check_state"],
        "last_successful_check": config["last_successful_check"],
        "synthetic_demonstration": {
            "enabled": bool(settings.efm_demo_mode),
            "operating_profile": "isolated_demonstration" if settings.efm_demo_mode else "operational_application",
            "control": "Deployment configuration; this page does not change EFM_DEMO_MODE.",
        },
    }


def interpret_question(question: str) -> tuple[str, dict[str, Any]]:
    """Return only a fixed business intent and a validated period."""
    text = " ".join(question.casefold().split())
    now = business_date()
    period: dict[str, date] = {}
    month = re.search(r"\b(january|february|march|april|may|june|july|august|september|october|november|december)\s+(20\d{2})\b", text)
    month_map = {name: index for index, name in enumerate(("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"))}
    if month:
        month_num = month_map[month.group(1)] + 1
        year = int(month.group(2))
        start = date(year, month_num, 1)
        end = date(year + (month_num == 12), 1 if month_num == 12 else month_num + 1, 1) - timedelta(days=1)
        period = {"start": start, "end": end}
    else:
        month_bounds = date(now.year, now.month, 1)
        has_previous_month = bool(re.search(r"\b(previous|last) month\b", text))
        has_current_month = bool(re.search(r"\b(this|current) month\b", text))
        if has_previous_month and has_current_month:
            period = {"start": month_bounds, "end": now}
        elif has_previous_month:
            end = month_bounds - timedelta(days=1)
            period = {"start": date(end.year, end.month, 1), "end": end}
        elif has_current_month:
            period = {"start": month_bounds, "end": now}
        else:
            if re.search(r"\b(this|current) quarter\b", text):
                quarter_start_month = ((now.month - 1) // 3) * 3 + 1
                period = {"start": date(now.year, quarter_start_month, 1), "end": now}
            elif re.search(r"\b(previous|last) quarter\b", text):
                current_start_month = ((now.month - 1) // 3) * 3 + 1
                current_start = date(now.year, current_start_month, 1)
                previous_end = current_start - timedelta(days=1)
                previous_start_month = ((previous_end.month - 1) // 3) * 3 + 1
                period = {"start": date(previous_end.year, previous_start_month, 1), "end": previous_end}
            six = re.search(r"\blast\s+(\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s+months?\b", text)
            if not period and six:
                number_words = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
                    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}
                count = min(max(int(six.group(1)) if six.group(1).isdigit() else number_words[six.group(1)], 1), 60)
                # Include the current month and the preceding count - 1 months.
                month_offset = now.month - count + 1
                year = now.year + (month_offset - 1) // 12
                month_num = (month_offset - 1) % 12 + 1
                period = {"start": date(year, month_num, 1), "end": now}
            elif not period:
                date_range = re.search(r"\b(?:from|between)\s+(\d{4}-\d{2}-\d{2})\s+(?:to|and)\s+(\d{4}-\d{2}-\d{2})\b", text)
                if date_range:
                    period = {"start": date.fromisoformat(date_range.group(1)), "end": date.fromisoformat(date_range.group(2))}
    if period:
        if period["start"] > period["end"]:
            raise ValueError("The reporting period start must be on or before its end.")
        if (period["end"] - period["start"]).days > MAX_PERIOD_DAYS:
            raise ValueError("Choose a reporting period of five years or less.")

    if any(term in text for term in ("coordination", "departmental request", "department request", "pending request", "overdue request", "outstanding request", "open request", "awaiting response", "request backlog", "departmental workload")):
        intent = "overdue_coordination" if "overdue" in text else "coordination_workload"
    elif "compare" in text or "comparison" in text or " versus " in f" {text} ":
        requested_breakdown = ("fraud type", "category", "branch", "channel", "severity", "status", "currency")
        intent = "unsupported" if any(dimension in text for dimension in requested_breakdown) else "period_comparison"
    elif any(term in text for term in ("monthly financial", "monthly loss", "monthly recovery", "monthly exposure", "monthly amount involved")):
        intent = "monthly_financial_by_currency"
    elif any(term in text for term in ("financial loss", "loss by currency", "amount recovered", "recovered amount", "recovered", "recovery", "financial exposure", "amount involved", "outstanding loss", "by currency")):
        intent = "financial_totals_by_currency"
    elif any(term in text for term in ("monthly trend", "incident trend", "trend for", "trend over", "by month")):
        intent = "monthly_trend"
    elif any(term in text for term in ("subtype", "subtypes", "sub-category", "sub category")):
        intent = "fraud_subtype_distribution"
    elif any(term in text for term in ("fraud type", "fraud types", "category", "categories", "fraud category")):
        intent = "fraud_type_distribution"
    elif any(term in text for term in ("branch", "branches", "by location")):
        intent = "branch_distribution"
    elif any(term in text for term in ("channel", "reporting source")):
        intent = "channel_distribution"
    elif "severity" in text:
        intent = "severity_distribution"
    elif "status" in text or "statuses" in text:
        intent = "status_distribution"
    elif any(term in text for term in ("how many", "count", "number of", "total incidents", "incident volume", "case volume", "number of cases", "incidents registered", "fraud cases recorded")):
        intent = "incident_count"
    else:
        intent = "unsupported"
    return intent, period


def _permissions_for_intent(intent: str, permissions: set[str], user_category: str) -> None:
    if intent in {"coordination_workload", "overdue_coordination"}:
        if "coordination.request.view" not in permissions or user_category not in {"EFM", "DEPARTMENT"}:
            raise PermissionError("Coordination summary access is required.")
        return
    if not permissions.intersection({INCIDENT_VIEW, INCIDENT_OVERSIGHT_VIEW}):
        raise PermissionError("Incident summary access is required.")


def _period_args(period: dict[str, date]) -> dict[str, date | None]:
    return {"start": period.get("start"), "end": period.get("end")}


def _charts(db: Session, period: dict[str, date]):
    return dashboard.charts(db, **_period_args(period))


def _summary(db: Session, period: dict[str, date]):
    return dashboard.summary(db, **_period_args(period))


def _rows(points) -> list[dict[str, Any]]:
    return [{"label": item.label, "count": item.count} for item in points]


def execute_question(*, db: Session, question: str, user_id, permissions: set[str], user_category: str) -> dict[str, Any]:
    if len(question.strip()) > 500 or not question.strip():
        raise ValueError("Enter a question of 1 to 500 characters.")
    intent, period = interpret_question(question)
    _permissions_for_intent(intent, permissions, user_category)
    if intent == "period_comparison" and not period:
        raise ValueError("Which two reporting periods should I compare? For example, compare this month with the previous month.")
    config = source_config(db)
    if not config["enabled"]:
        raise RuntimeError("The operational Intelligence source is disabled by an administrator.")
    if intent != "unsupported" and intent not in config["enabled_capabilities"]:
        raise RuntimeError("This Intelligence capability is disabled by an administrator.")
    # A bounded transaction-local guard for this fixed PostgreSQL query path.
    db.execute(text("SET LOCAL statement_timeout = '5000ms'"))
    allowed = config["enabled_capabilities"]
    results: dict[str, Any] = {}
    if intent == "unsupported":
        answer = "I cannot answer that from the currently approved operational summaries. Try incident counts, status/type/branch/channel/severity distributions, financial totals by currency, monthly trends, or authorized coordination workload."
        kind = "unsupported"
    elif intent in {"coordination_workload", "overdue_coordination"}:
        today = business_date()
        summary = coordination.coordination_summary(db, user_id, permissions, user_category=user_category,
            start_date=period.get("start"), end_date=period.get("end"))
        results = {"request_count": summary.request_count, "distinct_incident_count": summary.incident_count,
            "open_request_count": summary.open_request_count, "overdue_request_count": summary.overdue_request_count,
            "awaiting_department_response_count": summary.awaiting_department_response_count,
            "awaiting_efm_review_count": summary.awaiting_efm_review_count,
            "by_department": [{"department": item.department, "request_count": item.request_count, "overdue_count": item.overdue_count} for item in summary.by_department],
            "business_date": today.isoformat()}
        if intent == "overdue_coordination" and "overdue_coordination" not in allowed:
            raise RuntimeError("Overdue coordination analysis is disabled by an administrator.")
        answer = f"There are {summary.overdue_request_count} overdue requests in your authorized coordination scope." if intent == "overdue_coordination" else f"Your authorized coordination scope contains {summary.open_request_count} open requests from {summary.request_count} requests in the selected period."
        kind = "coordination"
    elif intent == "period_comparison":
        # Prefer named calendar periods when the question names their pair.
        start, end = period["start"], period["end"]
        if "quarter" in question.casefold() and re.search(r"\b(previous|last) quarter\b", question.casefold()):
            previous_end = start - timedelta(days=1)
            previous_start_month = ((previous_end.month - 1) // 3) * 3 + 1
            previous = {"start": date(previous_end.year, previous_start_month, 1), "end": previous_end}
        elif "month" in question.casefold() and re.search(r"\b(previous|last) month\b", question.casefold()):
            previous_end = start - timedelta(days=1)
            previous = {"start": date(previous_end.year, previous_end.month, 1), "end": previous_end}
        else:
            span = (end - start).days + 1
            previous = {"start": start - timedelta(days=span), "end": start - timedelta(days=1)}
        first, second = _summary(db, previous), _summary(db, period)
        results = {"previous_period": {"from": previous["start"].isoformat(), "to": previous["end"].isoformat(), "incident_count": first.total_incidents},
                   "selected_period": {"from": start.isoformat(), "to": end.isoformat(), "incident_count": second.total_incidents},
                   "difference": second.total_incidents - first.total_incidents}
        answer = f"Incident count changed from {first.total_incidents} in the previous period to {second.total_incidents} in the selected period ({second.total_incidents - first.total_incidents:+d})."
        kind = "comparison"
    elif intent in {"incident_count", "financial_totals_by_currency"}:
        summary = _summary(db, period)
        if intent == "incident_count":
            confirmed = "confirmed" in question.casefold() or "confirmed fraud" in question.casefold()
            count = summary.confirmed_incidents if confirmed else summary.total_incidents
            results = {"metric": "confirmed_incidents" if confirmed else "total_incidents", "count": count}
            answer = f"{count} {'confirmed ' if confirmed else ''}incidents were recorded in the selected period."
        else:
            results = {"financial_totals_by_currency": [item.model_dump() for item in summary.financial_totals_by_currency]}
            answer = "Financial exposure, loss, recovery, and outstanding values are grouped by original currency. No currencies are combined."
        kind = "analytics"
    elif intent == "status_distribution":
        charts = _charts(db, period)
        results = {"items": _rows(charts.by_status)}
        answer = "Incident status distribution for the selected reporting period."
        kind = "analytics"
    elif intent == "monthly_financial_by_currency":
        charts = _charts(db, period)
        recovery = "recovery" in question.casefold() or "recovered" in question.casefold()
        points = charts.monthly_recovery_by_currency if recovery else charts.monthly_financial_loss_by_currency
        results = {"monthly_amounts_by_currency": [item.model_dump() for item in points],
                   "measure": "amount_recovered" if recovery else "financial_loss"}
        answer = "Monthly amounts are grouped by original currency; no currency conversion or cross-currency total is applied."
        kind = "analytics"
    else:
        charts = _charts(db, period)
        chart_points = {
            "fraud_type_distribution": charts.by_fraud_type,
            "fraud_subtype_distribution": charts.by_fraud_subtype,
            "branch_distribution": charts.by_branch,
            "channel_distribution": charts.by_channel,
            "severity_distribution": charts.by_severity,
            "status_distribution": charts.by_status,
            "monthly_trend": charts.monthly,
        }[intent]
        results = {"items": _rows(chart_points)}
        label = {"fraud_type_distribution": "Fraud Type", "fraud_subtype_distribution": "Fraud Subtype", "branch_distribution": "Branch", "channel_distribution": "Reporting channel", "severity_distribution": "Severity", "status_distribution": "Incident status", "monthly_trend": "Month"}[intent]
        answer = f"{label} distribution for the selected reporting period." if intent != "monthly_trend" else "Monthly incident trend for the selected reporting period."
        kind = "analytics"

    period_json = {key: value.isoformat() for key, value in period.items()}
    if not period_json:
        period_json = {"from": None, "to": None}
    elif "start" in period:
        period_json = {"from": period["start"].isoformat(), "to": period["end"].isoformat()}
    generated = datetime.now(ZoneInfo(get_settings().business_timezone)).isoformat()
    return {"answer": answer, "answer_kind": kind, "source": "EFM-FIR operational PostgreSQL database",
        "source_mode": "operational", "execution_method": "deterministic_sqlalchemy_aggregates",
        "generated_at": generated, "reporting_period": period_json,
        "filters": {}, "results": results,
        "calculation": "Calculated by existing EFM-FIR SQLAlchemy services through the authenticated request session; no model SQL or record-level customer data was used.",
        "limitations": ["Results reflect the user's current backend permissions and source data quality.", "No external sources were queried."],
        "ai_used": False}


def test_primary_source(db: Session) -> dict[str, Any]:
    started = datetime.now(ZoneInfo(get_settings().business_timezone))
    db.execute(text("SET LOCAL statement_timeout = '5000ms'"))
    db.execute(select(1)).scalar_one()
    return {"state": "available", "checked_at": started.isoformat(), "last_successful_check": started.isoformat()}
