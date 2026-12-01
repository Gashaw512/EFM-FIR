from datetime import date
from types import SimpleNamespace

import pytest

from app.models import SystemSetting
from app.services import operational_intelligence as service


class ConfigSession:
    def __init__(self, setting=None):
        self.setting = setting

    def get(self, model, key):
        assert model is SystemSetting
        assert key == service.SETTING_KEY
        return self.setting

    def execute(self, _statement):
        return None


def test_default_source_is_the_existing_operational_source_without_credentials():
    result = service.source_summary(ConfigSession())
    assert result["source_id"] == "efm_fir_operational"
    assert result["primary"] is True
    assert result["connection"] == "Existing EFM-FIR SQLAlchemy session and typed application services"
    assert result["credentials_exposed"] is False
    assert result["capability_access"]["incident_count"] == "Incident view or administrator oversight"
    assert "active department membership scope" in result["capability_access"]["coordination_workload"]
    assert result["enabled"] is False
    assert "database_url" not in result and "password" not in result
    from app.schemas.operational_intelligence import OperationalSourceStatus
    assert OperationalSourceStatus.model_validate(result).capability_access == result["capability_access"]


def test_ai_administration_status_is_system_admin_guarded_and_secret_free(monkeypatch):
    from app.api import intelligence as api

    route = next(route for route in api.router.routes if getattr(route, "path", "") == "/intelligence/ai-service-status")
    required = []
    for dependency in route.dependant.dependencies:
        checker = dependency.call
        if getattr(checker, "__name__", "") == "checker":
            required.extend(cell.cell_contents for cell in checker.__closure__ or ())
    assert "system.health.manage" in required

    monkeypatch.setattr(api, "get_settings", lambda: SimpleNamespace(efm_demo_mode=False))
    monkeypatch.setattr(api, "runtime_policy", lambda _settings: SimpleNamespace(enabled=False))
    monkeypatch.setattr(api.local_ai, "status", lambda _settings: {
        "requested_enabled": False, "available": False, "effective_state": "deployment_disabled",
        "provider": None, "model": None, "model_version": None, "inference_preflight": "blocked",
        "message": "Demonstration model is disabled.", "password": "must-not-leak", "base_url": "http://secret",
    })
    result = api.get_ai_service_status()
    assert result["operational_model"]["status"] == "not_configured"
    assert result["demonstration_model"]["workspace_enabled"] is False
    assert "password" not in str(result) and "must-not-leak" not in str(result) and "base_url" not in str(result)
    from app.schemas.operational_intelligence import IntelligenceAiServiceStatus
    assert IntelligenceAiServiceStatus.model_validate(result).demonstration_model.model == result["demonstration_model"]["model"]


@pytest.mark.parametrize(("question", "expected"), [
    ("How many incidents were registered this month?", "incident_count"),
    ("What is the case volume for the current month?", "incident_count"),
    ("Which Fraud Types have highest volume?", "fraud_type_distribution"),
    ("Show incidents by branch", "branch_distribution"),
    ("Show status distribution", "status_distribution"),
    ("Compare this month with the previous month", "period_comparison"),
    ("Compare this month and last month by fraud category", "unsupported"),
    ("Show monthly financial loss by original currency", "monthly_financial_by_currency"),
    ("Show monthly incident trend for the last six months", "monthly_trend"),
    ("Total financial loss by currency", "financial_totals_by_currency"),
    ("How much has been recovered?", "financial_totals_by_currency"),
    ("Show monthly exposure by original currency", "monthly_financial_by_currency"),
    ("Show departmental request backlog", "coordination_workload"),
    ("Which departments have overdue requests?", "overdue_coordination"),
    ("Run arbitrary SQL select * from users", "unsupported"),
])
def test_question_parser_selects_only_allowlisted_intents(question, expected):
    intent, _period = service.interpret_question(question)
    assert intent == expected


def test_department_user_cannot_query_incident_aggregates_even_if_membership_exists():
    with pytest.raises(PermissionError):
        service._permissions_for_intent("incident_count", {"coordination.request.view"}, "DEPARTMENT")


def test_department_user_may_only_use_department_scoped_coordination_service():
    service._permissions_for_intent("overdue_coordination", {"coordination.request.view"}, "DEPARTMENT")
    with pytest.raises(PermissionError):
        service._permissions_for_intent("overdue_coordination", {"coordination.request.view"}, "")


def test_reporting_period_is_business_date_bounded_and_comparison_asks_for_missing_period():
    intent, period = service.interpret_question("How many incidents were registered during October 2026?")
    assert intent == "incident_count"
    assert period == {"start": date(2026, 10, 1), "end": date(2026, 10, 31)}
    with pytest.raises(ValueError, match="Which two reporting periods"):
        service.execute_question(db=ConfigSession(), question="Compare incident volume", user_id="u",
            permissions={"incident.view"}, user_category="EFM")


@pytest.mark.parametrize(("question", "current", "previous"), [
    ("Compare this month with the previous month", (date(2026, 11, 1), date(2026, 11, 27)), (date(2026, 10, 1), date(2026, 10, 31))),
    ("Compare this quarter with the previous quarter", (date(2026, 10, 1), date(2026, 11, 27)), (date(2026, 7, 1), date(2026, 9, 30))),
])
def test_calendar_period_comparison_uses_current_and_previous_period(monkeypatch, question, current, previous):
    import json
    monkeypatch.setattr(service, "business_date", lambda: date(2026, 11, 27))
    intent, parsed_period = service.interpret_question(question)
    assert intent == "period_comparison"
    assert (parsed_period["start"], parsed_period["end"]) == current
    row = SystemSetting(key=service.SETTING_KEY, value=json.dumps({"enabled": True, "last_check_state": "available",
        "enabled_capabilities": sorted(service.ALLOWED_CAPABILITIES)}))
    calls = []

    def summary(_db, **filters):
        calls.append(filters)
        return SimpleNamespace(total_incidents=len(calls))

    monkeypatch.setattr(service.dashboard, "summary", summary)
    result = service.execute_question(db=ConfigSession(row), question=question, user_id="user",
        permissions={"incident.view"}, user_category="EFM")
    assert (calls[0]["start"], calls[0]["end"]) == previous
    assert (calls[1]["start"], calls[1]["end"]) == current
    assert result["answer_kind"] == "comparison"


def test_last_six_month_period_is_bounded_to_six_calendar_months(monkeypatch):
    from datetime import date

    monkeypatch.setattr(service, "business_date", lambda: date(2026, 11, 27))
    _intent, period = service.interpret_question("Show incident trend for the last six months")
    assert period == {"start": date(2026, 6, 1), "end": date(2026, 11, 27)}


def test_status_distribution_uses_status_chart_not_financial_totals(monkeypatch):
    import json

    class ChartsSession(ConfigSession):
        def execute(self, _statement):
            return None

        def get(self, model, key):
            assert model is SystemSetting and key == service.SETTING_KEY
            return SystemSetting(key=service.SETTING_KEY, value=json.dumps({"enabled": True, "last_check_state": "available",
                "enabled_capabilities": sorted(service.ALLOWED_CAPABILITIES)}))

    monkeypatch.setattr(service.dashboard, "charts", lambda _db, **_filters: SimpleNamespace(
        by_status=[SimpleNamespace(label="Submitted", count=3)]))
    result = service.execute_question(db=ChartsSession(), question="Show incident status distribution", user_id="u",
        permissions={"incident.view"}, user_category="EFM")
    assert result["results"] == {"items": [{"label": "Submitted", "count": 3}]}


def test_currency_results_remain_per_currency(monkeypatch):
    class FakeSession(ConfigSession):
        def execute(self, _statement):
            return None

    summary = SimpleNamespace(financial_totals_by_currency=[
        SimpleNamespace(model_dump=lambda: {"currency": "ETB", "financial_loss": "10.00"}),
        SimpleNamespace(model_dump=lambda: {"currency": "USD", "financial_loss": "2.00"}),
    ])
    import json
    row = SystemSetting(key=service.SETTING_KEY, value=json.dumps({"enabled": True, "last_check_state": "available",
        "enabled_capabilities": sorted(service.ALLOWED_CAPABILITIES)}))
    class EnabledSession(FakeSession):
        def get(self, model, key):
            assert model is SystemSetting and key == service.SETTING_KEY
            return row
    monkeypatch.setattr(service.dashboard, "summary", lambda _db, **_filters: summary)
    result = service.execute_question(db=EnabledSession(), question="Show financial loss by currency", user_id="user",
        permissions={"incident.view"}, user_category="EFM")
    currencies = [row["currency"] for row in result["results"]["financial_totals_by_currency"]]
    assert currencies == ["ETB", "USD"]
    assert result["source_mode"] == "operational"
    assert result["ai_used"] is False


def test_disabled_source_does_not_fall_back_to_synthetic(monkeypatch):
    import json
    row = SystemSetting(key=service.SETTING_KEY, value=json.dumps({"enabled": False, "enabled_capabilities": sorted(service.ALLOWED_CAPABILITIES)}))
    with pytest.raises(RuntimeError, match="operational Intelligence source is disabled"):
        service.execute_question(db=ConfigSession(row), question="How many incidents?", user_id="user",
            permissions={"incident.view"}, user_category="EFM")


def test_disabled_capability_is_rejected_before_analytics(monkeypatch):
    import json
    row = SystemSetting(key=service.SETTING_KEY, value=json.dumps({"enabled": True, "last_check_state": "available",
        "enabled_capabilities": ["status_distribution"]}))
    with pytest.raises(RuntimeError, match="capability is disabled"):
        service.execute_question(db=ConfigSession(row), question="How many incidents?", user_id="user",
            permissions={"incident.view"}, user_category="EFM")


def test_unsupported_sql_like_question_does_not_run_or_fall_back_to_demo():
    import json
    row = SystemSetting(key=service.SETTING_KEY, value=json.dumps({"enabled": True, "last_check_state": "available",
        "enabled_capabilities": sorted(service.ALLOWED_CAPABILITIES)}))
    result = service.execute_question(db=ConfigSession(row), question="Run SQL select * from app_users", user_id="user",
        permissions={"incident.view"}, user_category="EFM")
    assert result["answer_kind"] == "unsupported"
    assert result["source_mode"] == "operational"
    assert result["ai_used"] is False
    assert "synthetic" not in result["answer"].casefold()


def test_unverified_default_source_cannot_execute_or_become_active():
    assert service.source_config(ConfigSession())["enabled"] is False
    with pytest.raises(RuntimeError, match="source is disabled"):
        service.execute_question(db=ConfigSession(), question="How many incidents?", user_id="user",
            permissions={"incident.view"}, user_category="EFM")

