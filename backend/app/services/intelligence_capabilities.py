"""Small allow-list of deterministic intelligence operations available to orchestration."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Capability:
    key: str
    label: str
    description: str
    permissions: frozenset[str]
    filters: tuple[str, ...]
    source: str
    evidence: str
    profiles: frozenset[str] = frozenset({"isolated_demonstration"})
    request_terms: tuple[str, ...] = ()
    suggested_questions: tuple[str, ...] = ()
    metric_keys: tuple[str, ...] = ()

    def allowed_for(self, granted: set[str]) -> bool:
        return bool(self.permissions.intersection(granted))


CAPABILITIES: dict[str, Capability] = {
    "incident_count": Capability("incident_count", "Confirmed incident count", "Count confirmed synthetic incidents in a selected period.", frozenset({"incident.view", "incident.oversight.view"}), ("period", "category", "region", "department", "method"), "Synthetic EFM-FIR confirmed incident fixture", "Inclusive period and selected filters; record references only when incident.view is granted.", request_terms=("how many", "count", "number of", "total number", "incident volume", "case volume", "frequency", "how often"), suggested_questions=("How many confirmed fraud incidents were recorded over the last six months?",), metric_keys=("confirmed_incident_count",)),
    "category_distribution": Capability("category_distribution", "Category distribution", "Summarize recorded confirmed incident counts by category.", frozenset({"incident.view", "incident.oversight.view"}), ("period", "category", "region", "department", "method"), "Synthetic EFM-FIR confirmed incident fixture", "Deterministic grouping by recorded category.", request_terms=("categor", "classification", "fraud type"), suggested_questions=("Which fraud categories have the highest occurrence?",), metric_keys=("confirmed_incident_count",)),
    "region_distribution": Capability("region_distribution", "Regional distribution", "Summarize recorded confirmed incident counts by region.", frozenset({"incident.view", "incident.oversight.view"}), ("period", "category", "region", "department", "method"), "Synthetic EFM-FIR confirmed incident fixture", "Deterministic grouping by illustrative fixture region.", request_terms=("region", "regional", "geographic", "location", "area"), suggested_questions=("Which regions have the highest incident concentration?",), metric_keys=("confirmed_incident_count",)),
    "method_distribution": Capability("method_distribution", "Recorded method distribution", "Summarize recorded methods without asserting causation or prediction.", frozenset({"incident.view", "incident.oversight.view"}), ("period", "category", "region", "department", "method"), "Synthetic EFM-FIR confirmed incident fixture", "Descriptive grouping of recorded method values.", request_terms=("method", "scheme", "technique", "approach", "pattern"), suggested_questions=("What are the most common recorded fraud methods?",), metric_keys=("confirmed_incident_count",)),
    "financial_exposure": Capability("financial_exposure", "Financial loss by original currency", "Summarize synthetic recorded financial loss, preserving the source currency.", frozenset({"incident.view", "incident.oversight.view"}), ("period", "category", "region", "department", "method"), "Synthetic EFM-FIR confirmed incident fixture", "Exact backend decimal arithmetic; financial loss is grouped by original currency, never converted or combined.", request_terms=("financial loss", "loss amount", "financial", "loss", "exposure", "recovery", "recovered"), suggested_questions=("What is the recorded financial loss by currency?",), metric_keys=("financial_loss_by_currency",)),
    "period_comparison": Capability("period_comparison", "Period comparison", "Compare confirmed incident counts across explicit reporting periods.", frozenset({"incident.view", "incident.oversight.view"}), ("period", "category", "region", "department", "method"), "Synthetic EFM-FIR confirmed incident fixture", "Inclusive interval counts; difference is later period minus earlier period.", request_terms=("compare periods", "period comparison", "compare quarters", "versus", "vs"), suggested_questions=("Compare the current quarter with the previous quarter.",), metric_keys=("confirmed_incident_count",)),
    "trend": Capability("trend", "Historical trend", "Summarize monthly confirmed incident counts.", frozenset({"incident.view", "incident.oversight.view"}), ("period", "category", "region", "department", "method"), "Synthetic EFM-FIR confirmed incident fixture", "Descriptive monthly grouping; no forecast or causation.", request_terms=("trend", "increase", "increased", "rise", "growth", "decrease", "decline", "change over time", "monthly"), suggested_questions=("How did confirmed incident volumes change over time?",), metric_keys=("confirmed_incident_count",)),
    "coordination_summary": Capability("coordination_summary", "Coordination summary", "Summarize non-closed synthetic coordination requests and overdue counts.", frozenset({"incident.view"}), ("department",), "Synthetic departmental coordination fixture", "Non-closed requests grouped by current receiving department; overdue means due date before today.", request_terms=("coordination", "request", "outstanding", "overdue", "follow-up", "task status"), suggested_questions=("Which departments have outstanding coordination requests?",), metric_keys=("open_coordination_requests", "overdue_coordination_requests")),
}


METRICS: dict[str, dict] = {
    "confirmed_incident_count": {
        "label": "Confirmed incident count",
        "definition": "Number of records explicitly marked confirmed in the synthetic EFM-FIR fixture within the inclusive requested date range and filters.",
        "method": "Deterministic count of matching confirmed fixture rows.",
        "source": "Synthetic EFM-FIR confirmed incident fixture",
        "limitations": ["This fixture is synthetic and incomplete by design; it is not a bank-wide operational measure."],
    },
    "financial_loss_by_currency": {
        "label": "Recorded financial loss by original currency",
        "definition": "Sum of the recorded financial_loss field for matching confirmed fixture rows, grouped by original currency.",
        "method": "Exact Decimal addition; currencies are neither converted nor combined.",
        "source": "Synthetic EFM-FIR confirmed incident fixture",
        "limitations": ["Financial loss is not amount involved, recovered amount, outstanding balance, or a cross-currency total."],
    },
    "open_coordination_requests": {
        "label": "Open synthetic coordination requests",
        "definition": "Synthetic coordination requests whose current status is not Closed.",
        "method": "Count process-local demonstration requests by current receiving department.",
        "source": "Synthetic departmental coordination fixture",
        "limitations": ["Process-local requests reset on backend restart and do not represent operational departmental workload."],
    },
    "overdue_coordination_requests": {
        "label": "Overdue synthetic coordination requests",
        "definition": "Open synthetic requests with a due date earlier than the server's current date.",
        "method": "Deterministic comparison of request due date and server date.",
        "source": "Synthetic departmental coordination fixture",
        "limitations": ["No working-day calendar, approved SLA, reminder, or escalation policy is implemented."],
    },
}

DIMENSIONS: dict[str, dict] = {
    "period": {"label": "Reporting period", "aliases": ["date range", "time period", "quarter", "month", "year"], "source": "Incident date in synthetic fixture"},
    "category": {"label": "Fraud category", "aliases": ["classification", "fraud type"], "source": "Recorded category in synthetic fixture"},
    "region": {"label": "Region", "aliases": ["regional", "geographic area", "location"], "source": "Illustrative fixture attribute; not live organizational geography"},
    "department": {"label": "Department", "aliases": ["responsible department", "receiving department"], "source": "Illustrative fixture or process-local request attribute, depending on metric"},
    "method": {"label": "Recorded fraud method", "aliases": ["scheme", "technique", "approach"], "source": "Recorded method in synthetic fixture; descriptive only"},
}


def available_capabilities(permissions: set[str], profile: str) -> list[Capability]:
    return [item for item in CAPABILITIES.values()
            if profile in item.profiles and item.allowed_for(permissions)]


def capability_metadata(permissions: set[str], profile: str) -> list[dict]:
    return [{"key": item.key, "label": item.label, "description": item.description,
             "filters": list(item.filters), "source": item.source, "evidence": item.evidence,
             "metric_keys": list(item.metric_keys),
             "suggested_questions": list(item.suggested_questions)}
            for item in available_capabilities(permissions, profile)]


def business_semantics(permissions: set[str], profile: str) -> dict:
    """Return only metric and dimension definitions reachable through enabled capabilities."""
    capabilities = available_capabilities(permissions, profile)
    metric_keys = {key for item in capabilities for key in item.metric_keys}
    dimension_keys = {key for item in capabilities for key in item.filters}
    return {
        "metrics": {key: METRICS[key] for key in sorted(metric_keys) if key in METRICS},
        "dimensions": {key: DIMENSIONS[key] for key in sorted(dimension_keys) if key in DIMENSIONS},
    }
