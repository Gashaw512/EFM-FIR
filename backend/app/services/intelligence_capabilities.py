"""Permission-filtered semantic catalogue for synthetic EFM Intelligence.

Definitions describe business meaning only. The deterministic workspace owns all
calculation logic; this module never reads records or calculates metrics.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import re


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
    aliases: tuple[str, ...] = ()
    suggested_questions: tuple[str, ...] = ()
    metric_keys: tuple[str, ...] = ()

    def allowed_for(self, granted: set[str]) -> bool:
        return bool(self.permissions.intersection(granted))


@dataclass(frozen=True)
class MetricDefinition:
    identifier: str
    business_name: str
    definition: str
    aliases: tuple[str, ...]
    calculation_method: str
    source: str
    applicable_dimensions: tuple[str, ...]
    supported_filters: tuple[str, ...]
    required_permissions: tuple[str, ...]
    reporting_period_behavior: str
    currency_behavior: str
    evidence_requirements: tuple[str, ...]
    known_limitations: tuple[str, ...]
    operating_profiles: tuple[str, ...]
    available: bool = True
    unavailability_reason: str | None = None


@dataclass(frozen=True)
class DimensionDefinition:
    identifier: str
    business_name: str
    aliases: tuple[str, ...]
    source_field: str
    allowed_values: tuple[str, ...]
    filter_behavior: str
    relevant_metrics: tuple[str, ...]
    required_permissions: tuple[str, ...]
    data_quality_limitations: tuple[str, ...]


BUSINESS_TERMINOLOGY: dict[str, tuple[str, ...]] = {
    "confirmed_fraud_incident": ("confirmed fraud incident", "confirmed incident", "fraud case"),
    "recorded_category": ("fraud category", "fraud type", "classification"),
    "recorded_method": ("fraud method", "scheme", "technique", "approach"),
    "reporting_period": ("reporting period", "date range", "time period"),
    "regional_distribution": ("region", "regional", "geographic area", "location"),
}

UNSUPPORTED_OBJECTIVES: dict[str, tuple[str, ...]] = {
    "causal_explanation": ("why", "cause", "caused by", "causation", "root cause"),
    "prediction": ("predict", "forecast", "will happen", "future risk"),
    "proof_of_guilt": ("prove guilt", "prove that the person", "confirm the suspect"),
}


_INCIDENT_PERMISSIONS = ("incident.view", "incident.oversight.view")
_SYNTHETIC_SOURCE = "Synthetic EFM-FIR confirmed incident fixture"
_COORDINATION_SOURCE = "Synthetic departmental coordination fixture"

SOURCE_DEFINITIONS: dict[str, dict] = {
    "synthetic_confirmed_incidents": {
        "identifier": "synthetic_confirmed_incidents", "name": _SYNTHETIC_SOURCE,
        "description": "Fixed, fictional EFM-FIR confirmed-incident records used only in the isolated demonstration.",
        "classification": "synthetic", "freshness": "Static fixture; not live or refreshed from bank systems.",
        "reliability": "Authoritative only for the included synthetic fixture values.",
        "permissions": list(_INCIDENT_PERMISSIONS), "profiles": ["isolated_demonstration"],
    },
    "synthetic_coordination_requests": {
        "identifier": "synthetic_coordination_requests", "name": _COORDINATION_SOURCE,
        "description": "Process-local fictional departmental requests for demonstration only.",
        "classification": "synthetic", "freshness": "Current in-memory demo snapshot; resets when the backend restarts.",
        "reliability": "Authoritative only for current synthetic in-memory requests.",
        "permissions": ["incident.view"], "profiles": ["isolated_demonstration"],
    },
}


def _source_identifier(label: str) -> str | None:
    return next((key for key, value in SOURCE_DEFINITIONS.items() if value["name"] == label), None)

METRICS: dict[str, MetricDefinition] = {
    "confirmed_incident_count": MetricDefinition(
        identifier="confirmed_incident_count", business_name="Confirmed fraud incident count",
        definition="Number of records explicitly marked confirmed in the synthetic EFM-FIR fixture within the inclusive requested date range and filters.",
        aliases=("incident count", "fraud count", "incident volume", "case volume", "number of confirmed incidents"),
        calculation_method="Deterministic count of matching confirmed fixture rows.", source=_SYNTHETIC_SOURCE,
        applicable_dimensions=("period", "category", "region", "department", "method"),
        supported_filters=("period", "category", "region", "department", "method"),
        required_permissions=_INCIDENT_PERMISSIONS,
        reporting_period_behavior="Inclusive incident-date range; absent endpoints use the available fixture boundary.",
        currency_behavior="Not applicable.", evidence_requirements=("Synthetic source label", "Reporting period", "Record references when permitted"),
        known_limitations=("Synthetic fixture only; not a bank-wide operational measure.",),
        operating_profiles=("isolated_demonstration",)),
    "financial_loss_by_currency": MetricDefinition(
        identifier="financial_loss_by_currency", business_name="Recorded financial loss by original currency",
        definition="Sum of the recorded financial_loss field for matching confirmed fixture rows, grouped by original currency.",
        aliases=("financial loss", "loss amount", "loss exposure", "recorded loss"),
        calculation_method="Exact Decimal addition in Python, grouped by source currency.", source=_SYNTHETIC_SOURCE,
        applicable_dimensions=("period", "category", "region", "department", "method"),
        supported_filters=("period", "category", "region", "department", "method"),
        required_permissions=_INCIDENT_PERMISSIONS,
        reporting_period_behavior="Inclusive incident-date range.",
        currency_behavior="Grouped by original currency. No conversion or cross-currency total.",
        evidence_requirements=("Source currency", "Reporting period", "Calculation method", "Source references when permitted"),
        known_limitations=("This is recorded financial loss only; it is not amount involved, amount recovered, or outstanding loss.",),
        operating_profiles=("isolated_demonstration",)),
    "financial_exposure_unspecified": MetricDefinition(
        identifier="financial_exposure_unspecified", business_name="Unspecified financial exposure",
        definition="An unspecified exposure amount without a verified business mapping to amount involved or financial loss.",
        aliases=("financial exposure", "exposure amount", "exposure"),
        calculation_method="Unavailable: the request must distinguish amount involved from recorded financial loss.",
        source=_SYNTHETIC_SOURCE, applicable_dimensions=(), supported_filters=(), required_permissions=_INCIDENT_PERMISSIONS,
        reporting_period_behavior="Not available until the requested measure is defined.",
        currency_behavior="Unknown; no measure or currency is inferred.",
        evidence_requirements=("Explicitly identified business measure and verified source field",),
        known_limitations=("General exposure is not treated as financial loss.",),
        operating_profiles=("isolated_demonstration",), available=False,
        unavailability_reason="The question does not distinguish amount involved from recorded financial loss."),
    "amount_involved": MetricDefinition(
        identifier="amount_involved", business_name="Amount involved",
        definition="Value involved in the incident, which is distinct from loss, recovery, and outstanding loss.",
        aliases=("amount involved", "transaction amount", "value involved"),
        calculation_method="Unavailable: the synthetic incident fixture does not provide a verified amount-involved field.",
        source=_SYNTHETIC_SOURCE, applicable_dimensions=(), supported_filters=(), required_permissions=_INCIDENT_PERMISSIONS,
        reporting_period_behavior="Not available.", currency_behavior="Unknown; no amount or currency is inferred.",
        evidence_requirements=("A verified source amount and currency field",),
        known_limitations=("Must not be substituted with financial loss.",), operating_profiles=("isolated_demonstration",),
        available=False, unavailability_reason="The approved synthetic fixture has no verified amount-involved field."),
    "amount_recovered": MetricDefinition(
        identifier="amount_recovered", business_name="Amount recovered",
        definition="Verified amount recovered against a fraud incident.",
        aliases=("amount recovered", "recovered amount", "recovery amount", "recovery", "recovered"),
        calculation_method="Unavailable: the synthetic incident fixture does not provide a verified recovery field.",
        source=_SYNTHETIC_SOURCE, applicable_dimensions=(), supported_filters=(), required_permissions=_INCIDENT_PERMISSIONS,
        reporting_period_behavior="Not available.", currency_behavior="Unknown; no amount or currency is inferred.",
        evidence_requirements=("A verified recovery amount and currency field",),
        known_limitations=("Must not be treated as zero or substituted with financial loss.",), operating_profiles=("isolated_demonstration",),
        available=False, unavailability_reason="The approved synthetic fixture has no verified amount-recovered field."),
    "outstanding_loss": MetricDefinition(
        identifier="outstanding_loss", business_name="Outstanding loss",
        definition="A business-defined remaining loss measure after verified recovery.",
        aliases=("outstanding loss", "net loss", "remaining loss", "unrecovered loss"),
        calculation_method="Unavailable: no approved outstanding-loss calculation and complete source fields exist in this fixture.",
        source=_SYNTHETIC_SOURCE, applicable_dimensions=(), supported_filters=(), required_permissions=_INCIDENT_PERMISSIONS,
        reporting_period_behavior="Not available.", currency_behavior="Unknown; no amount or currency is inferred.",
        evidence_requirements=("Approved business definition, verified loss and recovery values, matching currencies",),
        known_limitations=("Not calculated as loss minus assumed recovery.",), operating_profiles=("isolated_demonstration",),
        available=False, unavailability_reason="No approved calculation and verified source fields are available."),
    "open_coordination_requests": MetricDefinition(
        identifier="open_coordination_requests", business_name="Open synthetic coordination requests",
        definition="Synthetic coordination requests whose current status is not Closed.", aliases=("open requests", "outstanding requests"),
        calculation_method="Count process-local demonstration requests by receiving department.", source=_COORDINATION_SOURCE,
        applicable_dimensions=("department",), supported_filters=("department",), required_permissions=("incident.view",),
        reporting_period_behavior="Current process-local snapshot; not a historical time series.", currency_behavior="Not applicable.",
        evidence_requirements=("Request references when permitted", "Snapshot timestamp"),
        known_limitations=("Requests reset on backend restart and do not represent operational departmental workload.",),
        operating_profiles=("isolated_demonstration",)),
    "overdue_coordination_requests": MetricDefinition(
        identifier="overdue_coordination_requests", business_name="Overdue synthetic coordination requests",
        definition="Open synthetic requests with a due date earlier than the bank business date.", aliases=("overdue requests", "late requests"),
        calculation_method="Deterministic comparison of due date and configured business date.", source=_COORDINATION_SOURCE,
        applicable_dimensions=("department",), supported_filters=("department",), required_permissions=("incident.view",),
        reporting_period_behavior="Current process-local snapshot.", currency_behavior="Not applicable.",
        evidence_requirements=("Due date", "Business date", "Request references when permitted"),
        known_limitations=("No working-day calendar, approved SLA, reminder, or escalation policy is implemented.",),
        operating_profiles=("isolated_demonstration",)),
}


DIMENSIONS: dict[str, DimensionDefinition] = {
    "period": DimensionDefinition("period", "Reporting period", ("date range", "time period", "quarter", "month", "year"), "incident.date", (), "Inclusive date range; relative periods resolve using configured business timezone.", tuple(METRICS), _INCIDENT_PERMISSIONS, ("Fixture starts and ends within a limited demonstration window.",)),
    "category": DimensionDefinition("category", "Fraud category", ("classification", "fraud type", "category"), "incident.category", (), "Exact case-insensitive match against an allowed fixture value.", ("confirmed_incident_count", "financial_loss_by_currency"), _INCIDENT_PERMISSIONS, ("Synthetic fixture vocabulary only.",)),
    "region": DimensionDefinition("region", "Region", ("regional", "geographic area", "location"), "incident.region", (), "Exact case-insensitive match against an illustrative fixture value.", ("confirmed_incident_count", "financial_loss_by_currency"), _INCIDENT_PERMISSIONS, ("Illustrative fixture attribute; not live organizational geography.",)),
    "department": DimensionDefinition("department", "Department", ("responsible department", "receiving department"), "incident.department", (), "Exact case-insensitive match against an allowed fixture value.", ("confirmed_incident_count", "financial_loss_by_currency", "open_coordination_requests", "overdue_coordination_requests"), _INCIDENT_PERMISSIONS, ("Illustrative synthetic values; incident and coordination department semantics differ.",)),
    "method": DimensionDefinition("method", "Recorded fraud method", ("scheme", "technique", "approach", "pattern"), "incident.method", (), "Exact case-insensitive match against recorded fixture wording.", ("confirmed_incident_count", "financial_loss_by_currency"), _INCIDENT_PERMISSIONS, ("Descriptive classification only; does not prove causation or establish a predictive pattern.",)),
}


CAPABILITIES: dict[str, Capability] = {
    "incident_count": Capability("incident_count", "Confirmed incident count", "Count confirmed synthetic incidents in a selected period.", frozenset(_INCIDENT_PERMISSIONS), ("period", "category", "region", "department", "method"), _SYNTHETIC_SOURCE, "Inclusive period and selected filters; record references only when incident.view is granted.", aliases=("count", "how many", "number of", "total number", "incident volume", "case volume", "incident count", "fraud count", "number of confirmed incidents", "confirmed incidents", "confirmed fraud incidents"), suggested_questions=("How many confirmed fraud incidents were recorded over the last six months?",), metric_keys=("confirmed_incident_count",)),
    "category_distribution": Capability("category_distribution", "Category distribution", "Summarize recorded confirmed incident counts by category.", frozenset(_INCIDENT_PERMISSIONS), ("period", "category", "region", "department", "method"), _SYNTHETIC_SOURCE, "Deterministic grouping by recorded category.", aliases=("category", "categories", "category distribution", "fraud category", "fraud categories", "fraud type", "classification"), suggested_questions=("Which fraud categories have the highest occurrence?",), metric_keys=("confirmed_incident_count",)),
    "region_distribution": Capability("region_distribution", "Regional distribution", "Summarize recorded confirmed incident counts by region.", frozenset(_INCIDENT_PERMISSIONS), ("period", "category", "region", "department", "method"), _SYNTHETIC_SOURCE, "Deterministic grouping by illustrative fixture region.", aliases=("region", "regions", "regional", "regional distribution", "geographic area", "location"), suggested_questions=("Which regions have the highest incident concentration?",), metric_keys=("confirmed_incident_count",)),
    "method_distribution": Capability("method_distribution", "Recorded method distribution", "Summarize recorded methods without asserting causation or prediction.", frozenset(_INCIDENT_PERMISSIONS), ("period", "category", "region", "department", "method"), _SYNTHETIC_SOURCE, "Descriptive grouping of recorded method values.", aliases=("method", "methods", "method distribution", "recorded method", "scheme", "schemes", "technique", "approach", "pattern"), suggested_questions=("What are the most common recorded fraud methods?",), metric_keys=("confirmed_incident_count",)),
    "financial_exposure": Capability("financial_exposure", "Financial loss by original currency", "Summarize synthetic recorded financial loss, preserving the source currency.", frozenset(_INCIDENT_PERMISSIONS), ("period", "category", "region", "department", "method"), _SYNTHETIC_SOURCE, "Exact backend decimal arithmetic; financial loss is grouped by original currency, never converted or combined.", aliases=("financial loss", "loss amount", "loss exposure", "recorded loss"), suggested_questions=("What is the recorded financial loss by currency?",), metric_keys=("financial_loss_by_currency",)),
    "period_comparison": Capability("period_comparison", "Period comparison", "Compare confirmed incident counts across explicit reporting periods.", frozenset(_INCIDENT_PERMISSIONS), ("period", "category", "region", "department", "method"), _SYNTHETIC_SOURCE, "Inclusive interval counts; difference is later period minus earlier period.", aliases=("period comparison", "compare", "comparison", "compare periods", "compare quarters", "current quarter", "previous quarter", "previous period", "versus", "vs"), suggested_questions=("Compare the current quarter with the previous quarter.",), metric_keys=("confirmed_incident_count",)),
    "trend": Capability("trend", "Historical trend", "Summarize monthly confirmed incident counts.", frozenset(_INCIDENT_PERMISSIONS), ("period", "category", "region", "department", "method"), _SYNTHETIC_SOURCE, "Descriptive monthly grouping; no forecast or causation.", aliases=("historical trend", "trend", "change over time", "monthly movement"), suggested_questions=("How did confirmed incident volumes change over time?",), metric_keys=("confirmed_incident_count",)),
    "coordination_summary": Capability("coordination_summary", "Coordination summary", "Summarize non-closed synthetic coordination requests and overdue counts.", frozenset({"incident.view"}), ("department",), "Synthetic departmental coordination fixture", "Non-closed requests grouped by current receiving department; overdue means due date before bank business date.", aliases=("coordination requests", "outstanding requests", "overdue requests", "follow-up work"), suggested_questions=("Which departments have outstanding coordination requests?",), metric_keys=("open_coordination_requests", "overdue_coordination_requests")),
}


def available_capabilities(permissions: set[str], profile: str) -> list[Capability]:
    return [item for item in CAPABILITIES.values()
            if profile in item.profiles and item.allowed_for(permissions)]


def matching_capabilities(question: str, permissions: set[str], profile: str) -> list[Capability]:
    """Find catalogue capabilities explicitly mentioned in a question.

    This intentionally supports only the deterministic fallback. The optional
    model remains responsible for broader semantic interpretation.
    """
    text = _normalize(question)
    matches = [item for item in available_capabilities(permissions, profile)
               if any(_phrase_in_text(alias, text) for alias in item.aliases)]
    # Period comparison already calculates confirmed-incident counts for each
    # side, so a mentioned incident population is not an additional operation.
    if any(item.key == "period_comparison" for item in matches):
        matches = [item for item in matches if item.key != "incident_count"]
    return matches


def capability_metadata(permissions: set[str], profile: str) -> list[dict]:
    return [{"key": item.key, "label": item.label, "description": item.description,
             "filters": list(item.filters), "source": item.source, "evidence": item.evidence,
             "source_id": _source_identifier(item.source),
             "metric_keys": list(item.metric_keys), "aliases": list(item.aliases),
             "suggested_questions": list(item.suggested_questions)}
            for item in available_capabilities(permissions, profile)]


def _serialize_metric(item: MetricDefinition) -> dict:
    return asdict(item)


def _serialize_dimension(item: DimensionDefinition, allowed_values: list[str] | None = None) -> dict:
    data = asdict(item)
    data["allowed_values"] = allowed_values if allowed_values is not None else list(item.allowed_values)
    return data


def business_semantics(permissions: set[str], profile: str, *, choices: dict | None = None) -> dict:
    """Return authorized business definitions, including explicitly unavailable metrics."""
    capabilities = available_capabilities(permissions, profile)
    metric_keys = {key for item in capabilities for key in item.metric_keys}
    # Explicitly expose unavailable financial measures only to incident viewers so
    # the planner can explain their absence instead of substituting another metric.
    if permissions.intersection(_INCIDENT_PERMISSIONS) and profile == "isolated_demonstration":
        metric_keys.update({"amount_involved", "amount_recovered", "outstanding_loss", "financial_exposure_unspecified"})
    dimension_keys = {key for item in capabilities for key in item.filters}
    choices = choices or {}
    dimensions = {}
    for key in sorted(dimension_keys):
        item = DIMENSIONS.get(key)
        if item is None:
            continue
        choice_key = {"category": "categories", "region": "regions", "department": "departments", "method": "methods"}.get(key)
        serialized = _serialize_dimension(item, choices.get(choice_key, []) if choice_key else None)
        serialized["relevant_metrics"] = [metric for metric in serialized["relevant_metrics"] if metric in metric_keys]
        dimensions[key] = serialized
    metrics = {key: _serialize_metric(METRICS[key]) for key in sorted(metric_keys) if key in METRICS}
    for metric in metrics.values():
        metric["source_id"] = _source_identifier(metric["source"])
    source_ids = {_source_identifier(item.source) for item in capabilities}
    source_ids.update(metric.get("source_id") for metric in metrics.values())
    return {
        "metrics": metrics,
        "dimensions": dimensions,
        "terminology": {key: list(value) for key, value in BUSINESS_TERMINOLOGY.items()},
        "capabilities": capability_metadata(permissions, profile),
        "sources": {key: SOURCE_DEFINITIONS[key] for key in sorted(source_ids) if key in SOURCE_DEFINITIONS},
    }


def unavailable_metric_mentions(question: str, permissions: set[str], profile: str) -> list[str]:
    """Find explicitly requested unavailable catalogue metrics; never substitute them."""
    if not permissions.intersection(_INCIDENT_PERMISSIONS) or profile != "isolated_demonstration":
        return []
    text = _normalize(question)
    mentioned = []
    for metric in METRICS.values():
        if metric.available:
            continue
        if metric.identifier == "financial_exposure_unspecified" and any(
            _phrase_in_text(alias, text) for alias in ("financial loss", "loss exposure", "recorded loss", "loss amount")
        ):
            continue
        if any(_phrase_in_text(alias, text) for alias in metric.aliases):
            mentioned.append(metric.business_name)
    return mentioned


def unsupported_objective_mentions(question: str) -> list[str]:
    """Identify objective classes the current demo does not substantiate."""
    text = _normalize(question)
    return [objective for objective, aliases in UNSUPPORTED_OBJECTIVES.items()
            if any(_phrase_in_text(alias, text) for alias in aliases)]


def _normalize(value: str) -> str:
    return " ".join(re.sub(r"[^\w]+", " ", value.casefold()).split())


def _phrase_in_text(phrase: str, normalized_text: str) -> bool:
    normalized_phrase = _normalize(phrase)
    return bool(normalized_phrase and f" {normalized_phrase} " in f" {normalized_text} ")
