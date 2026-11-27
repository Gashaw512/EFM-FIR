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

    def allowed_for(self, granted: set[str]) -> bool:
        return bool(self.permissions.intersection(granted))


CAPABILITIES: dict[str, Capability] = {
    "incident_count": Capability("incident_count", "Confirmed incident count", "Count confirmed synthetic incidents in a selected period.", frozenset({"incident.view", "incident.oversight.view"}), ("period", "category", "region", "department", "method"), "Synthetic EFM-FIR confirmed incident fixture", "Inclusive period and selected filters; record references only when incident.view is granted."),
    "category_distribution": Capability("category_distribution", "Category distribution", "Summarize recorded confirmed incident counts by category.", frozenset({"incident.view", "incident.oversight.view"}), ("period", "category", "region", "department", "method"), "Synthetic EFM-FIR confirmed incident fixture", "Deterministic grouping by recorded category."),
    "region_distribution": Capability("region_distribution", "Regional distribution", "Summarize recorded confirmed incident counts by region.", frozenset({"incident.view", "incident.oversight.view"}), ("period", "category", "region", "department", "method"), "Synthetic EFM-FIR confirmed incident fixture", "Deterministic grouping by illustrative fixture region."),
    "method_distribution": Capability("method_distribution", "Recorded method distribution", "Summarize recorded methods without asserting causation or prediction.", frozenset({"incident.view", "incident.oversight.view"}), ("period", "category", "region", "department", "method"), "Synthetic EFM-FIR confirmed incident fixture", "Descriptive grouping of recorded method values."),
    "financial_exposure": Capability("financial_exposure", "Financial exposure", "Summarize synthetic financial loss grouped by original currency.", frozenset({"incident.view", "incident.oversight.view"}), ("period", "category", "region", "department", "method"), "Synthetic EFM-FIR confirmed incident fixture", "Exact backend decimal arithmetic; currencies remain separate."),
    "period_comparison": Capability("period_comparison", "Period comparison", "Compare confirmed incident counts across explicit reporting periods.", frozenset({"incident.view", "incident.oversight.view"}), ("period", "category", "region", "department", "method"), "Synthetic EFM-FIR confirmed incident fixture", "Inclusive interval counts; difference is later period minus earlier period."),
    "trend": Capability("trend", "Historical trend", "Summarize monthly confirmed incident counts.", frozenset({"incident.view", "incident.oversight.view"}), ("period", "category", "region", "department", "method"), "Synthetic EFM-FIR confirmed incident fixture", "Descriptive monthly grouping; no forecast or causation."),
    "coordination_summary": Capability("coordination_summary", "Coordination summary", "Summarize non-closed synthetic coordination requests and overdue counts.", frozenset({"incident.view"}), ("department",), "Synthetic departmental coordination fixture", "Non-closed requests grouped by current receiving department; overdue means due date before today."),
}


def available_capabilities(permissions: set[str], profile: str) -> list[Capability]:
    return [item for item in CAPABILITIES.values()
            if profile in item.profiles and item.allowed_for(permissions)]


def capability_metadata(permissions: set[str], profile: str) -> list[dict]:
    return [{"key": item.key, "label": item.label, "description": item.description,
             "filters": list(item.filters), "source": item.source, "evidence": item.evidence}
            for item in available_capabilities(permissions, profile)]
