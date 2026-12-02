from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.services import operational_agent as agent


def test_catalogue_is_limited_to_real_operational_capabilities():
    from app.services.operational_intelligence import ALLOWED_CAPABILITIES

    assert set(agent.TOOL_CATALOGUE) == ALLOWED_CAPABILITIES
    assert all(item["permission"] and item["domain"] and item["limit"] for item in agent.TOOL_CATALOGUE.values())


def test_plan_rejects_unknown_tool_and_extra_executable_fields():
    with pytest.raises(Exception):
        agent.ProposedPlan.model_validate({"operations": [{"tool": "drop_table", "sql": "select 1"}]})
    with pytest.raises(Exception):
        agent.ProposedPlan.model_validate({"operations": [], "command": "run"})


def test_plan_limits_tool_calls_and_period_size():
    with pytest.raises(Exception):
        agent.ProposedPlan(operations=[agent.ProposedOperation(tool="incident_count") for _ in range(5)])
    with pytest.raises(ValueError, match="five years"):
        agent._valid_period(agent.ProposedOperation(tool="incident_count", start="2010-01-01", end="2026-01-01"))


def test_context_is_user_scoped_and_clearable():
    agent.clear_user_context("agent-test")
    cid = "conversation-test"
    agent._save_context("agent-test", cid, [{"tool": "incident_count", "start": None, "end": None}])
    assert agent._load_context("agent-test", cid)[1][0]["tool"] == "incident_count"
    assert agent._load_context("other-user", cid)[1] == []
    agent.clear_user_context("agent-test")
    assert agent._load_context("agent-test", cid)[1] == []


def test_new_conversation_clears_only_selected_context():
    agent._save_context("agent-test", "first", [{"tool": "incident_count"}])
    agent._save_context("agent-test", "second", [{"tool": "branch_distribution"}])
    agent.clear_conversation_context("agent-test", "first")
    assert agent._load_context("agent-test", "first")[1] == []
    assert agent._load_context("agent-test", "second")[1][0]["tool"] == "branch_distribution"


def test_context_expiration_is_enforced():
    key = ("expired-user", "expired-conversation")
    agent._CONTEXTS[key] = agent._Context(datetime.now(timezone.utc) - timedelta(seconds=1), [{"tool": "incident_count"}])
    assert agent._load_context(*key)[1] == []


def test_department_user_cannot_select_incident_tools_even_with_incident_permission(monkeypatch):
    from app.services import operational_intelligence
    monkeypatch.setattr(operational_intelligence, "source_config", lambda _db: {"enabled": True, "enabled_capabilities": list(operational_intelligence.ALLOWED_CAPABILITIES)})
    plan = agent.ProposedPlan(operations=[agent.ProposedOperation(tool="incident_count")])
    monkeypatch.setattr(agent, "_model_plan", lambda *_: (plan, "model_used"))
    with pytest.raises(PermissionError):
        agent.answer(db=object(), question="question", user_id="department-user",
            permissions={"incident.view", "coordination.request.view"}, user_category="DEPARTMENT")


def test_authorization_for_all_steps_precedes_any_execution(monkeypatch):
    plan = agent.ProposedPlan(operations=[agent.ProposedOperation(tool="incident_count"), agent.ProposedOperation(tool="coordination_workload")])
    monkeypatch.setattr(agent, "_model_plan", lambda *_: (plan, "model_used"))
    db = SimpleNamespace()
    from app.services import operational_intelligence
    monkeypatch.setattr(operational_intelligence, "source_config", lambda _db: {"enabled": True, "enabled_capabilities": list(operational_intelligence.ALLOWED_CAPABILITIES)})
    monkeypatch.setattr(agent, "execute_question", lambda **_: pytest.fail("No step may run until all permissions pass"))
    with pytest.raises(PermissionError):
        agent.answer(db=db, question="question", user_id="efm-user", permissions={"incident.view"}, user_category="EFM")


def test_multi_step_plan_uses_existing_executor_and_keeps_currency_results_separate(monkeypatch):
    plan = agent.ProposedPlan(operations=[agent.ProposedOperation(tool="incident_count"), agent.ProposedOperation(tool="financial_totals_by_currency")])
    monkeypatch.setattr(agent, "_model_plan", lambda *_: (plan, "model_used"))
    from app.services import operational_intelligence
    monkeypatch.setattr(operational_intelligence, "source_config", lambda _db: {"enabled": True, "enabled_capabilities": list(operational_intelligence.ALLOWED_CAPABILITIES)})
    answers = iter([
        {"answer": "2 incidents", "results": {"count": 2}, "answer_kind": "analytics"},
        {"answer": "By currency", "results": {"financial_totals_by_currency": [{"currency": "ETB"}, {"currency": "USD"}]}, "answer_kind": "analytics"},
    ])
    monkeypatch.setattr(agent, "execute_question", lambda **_: next(answers))
    result = agent.answer(db=SimpleNamespace(), question="compare incidents and money", user_id="efm-user",
        permissions={"incident.view"}, user_category="EFM")
    assert result["answer_kind"] == "multi_step"
    assert len(result["steps"]) == 2
    assert result["steps"][1]["results"]["financial_totals_by_currency"][1]["currency"] == "USD"


def test_deterministic_followup_uses_only_compact_context():
    plan = agent._deterministic_plan("What about last month?", [{"tool": "incident_count", "start": None, "end": None}])
    assert plan.operations[0].tool == "incident_count"
    assert plan.operations[0].start and plan.operations[0].end


def test_ollama_receives_redacted_question_and_schema_limited_tool_catalogue(monkeypatch):
    from app.services import operational_ai, operational_intelligence

    config = {"enabled": True, "understanding_enabled": True, "connection_state": "connected", "response_timeout_seconds": 30,
        "max_response_tokens": 600}
    monkeypatch.setattr(operational_ai, "load_config", lambda _db: config)
    monkeypatch.setattr(operational_ai, "validate_config", lambda _config: None)
    monkeypatch.setattr(agent, "available_memory_bytes", lambda: agent.MIN_FREE_MEMORY_BYTES)
    class Settings:
        def model_copy(self, update): return self
    monkeypatch.setattr(operational_ai, "_provider_settings", lambda *_: Settings())
    monkeypatch.setattr(operational_intelligence, "source_config", lambda _db: {"enabled": True, "enabled_capabilities": list(operational_intelligence.ALLOWED_CAPABILITIES)})
    received = {}
    class Provider:
        def chat_result(self, messages, *, json_schema=None):
            received["messages"] = messages
            received["schema"] = json_schema
            return SimpleNamespace(status="provider_response", content='{"operations":[{"tool":"incident_count","start":null,"end":null,"qualifier":null}],"clarification":null,"request_kind":"information"}')
    monkeypatch.setattr(agent, "provider_for", lambda *_: Provider())
    plan, state = agent._model_plan(object(), "Count incidents from 2026-10-01; customer 12345 at user@example.test", [])
    assert state == "model_used"
    assert plan.operations[0].tool == "incident_count"
    prompt = str(received["messages"])
    assert "12345" not in prompt and "user@example.test" not in prompt
    assert "2026-10-01" in prompt
    assert received["schema"] is not None
    assert "data_source" in prompt and "result_structure" in prompt


def test_model_unavailable_uses_deterministic_path_without_demo_fallback(monkeypatch):
    from app.services import operational_intelligence
    class Db:
        def get(self, *_): return None
    monkeypatch.setattr(operational_intelligence, "source_config", lambda _db: {"enabled": True, "enabled_capabilities": list(operational_intelligence.ALLOWED_CAPABILITIES)})
    monkeypatch.setattr(agent, "execute_question", lambda **_: {"answer": "3 incidents", "answer_kind": "analytics", "results": {"count": 3}, "source_mode": "operational"})
    result = agent.answer(db=Db(), question="How many incidents?", user_id="efm", permissions={"incident.view"}, user_category="EFM")
    assert result["planner_status"] == "model_unavailable"
    assert result["answer"] == "3 incidents"
    assert result["source_mode"] == "operational"


def test_clarification_retains_only_proposed_tool_context(monkeypatch):
    from app.services import operational_intelligence
    monkeypatch.setattr(operational_intelligence, "source_config", lambda _db: {"enabled": True, "enabled_capabilities": list(operational_intelligence.ALLOWED_CAPABILITIES)})
    candidate = agent.ProposedOperation(tool="incident_count")
    plan = agent.ProposedPlan(operations=[candidate], clarification="Which period should I use?")
    monkeypatch.setattr(agent, "_model_plan", lambda *_: (plan, "model_used"))
    result = agent.answer(db=SimpleNamespace(), question="Compare two periods", user_id="clarify-user",
        permissions={"incident.view"}, user_category="EFM", conversation_id="clarify-id")
    assert result["answer_kind"] == "clarification"
    stored = agent._load_context("clarify-user", result["conversation_id"])[1]
    assert stored == [{"tool": "incident_count", "start": None, "end": None, "qualifier": None}]
    assert "question" not in str(stored)

