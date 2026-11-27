"""Pure unit tests for the synthetic-only intelligence parser and answer builder."""
from io import BytesIO, StringIO
import csv
from datetime import date, timedelta

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from openpyxl import Workbook
from types import SimpleNamespace

from app.api.deps import AuthContext, get_auth_context
from app.api.intelligence_demo import _require, router
from app.db.session import get_db
from app.services.intelligence_demo import (
    EFM_SYNTHETIC_RECORDS,
    SYNTHETIC_COLUMNS,
    compare_synthetic_sources,
    import_clari5_synthetic_report,
    knowledge_answer,
)
from app.services import intelligence_workspace
from app.services.intelligence_workspace import analytics, answer_question
from app.services import coordination_demo, local_ai
from app.services.intelligence_conversations import ConversationStore, conversations
from app.core.config import Settings, require_demo_database_scope, validate_demo_database_scope


class AuditOnlyDatabase:
    """Capture audit additions without connecting to or mutating any database."""
    def __init__(self):
        self.added = []
        self.commits = 0

    def add(self, record):
        self.added.append(record)

    def commit(self):
        self.commits += 1


def api_client(permissions):
    app = FastAPI()
    app.include_router(router, prefix="/api")
    audit_db = AuditOnlyDatabase()
    user = SimpleNamespace(id="synthetic-test-user", full_name="Synthetic Test User")
    auth = AuthContext(user=user, permissions=set(permissions), jti="synthetic-jti", token_expires_at=None)
    app.dependency_overrides[get_auth_context] = lambda: auth
    app.dependency_overrides[get_db] = lambda: audit_db
    return TestClient(app), audit_db


def sample_csv(rows=None):
    stream = StringIO()
    writer = csv.writer(stream)
    writer.writerow(SYNTHETIC_COLUMNS)
    writer.writerows(rows or [["SYNTHETIC", "C5-SYN-RPT-2026-Q1", "C5-SYN-ALT-001", "2026-01-25", "Digital channel activity", "Mobile Banking", "6", "485000.00", "ETB", "Reviewed"]])
    return stream.getvalue().encode()


def test_deterministic_answer_has_citations_and_keeps_currencies_separate():
    result = knowledge_answer("Summarize the confirmed incidents and financial loss", can_view_records=True)
    assert result["mode"] == "deterministic_demo"
    assert "no AI model used" in result["mode_label"]
    assert result["record_count"] == len(result["citations"]) == len(EFM_SYNTHETIC_RECORDS)
    assert set(result["calculation"]["currencies"]) == {"ETB", "USD", "EUR"}
    assert "not combined" in result["answer"]


def test_oversight_answer_hides_record_level_references():
    result = knowledge_answer("Summarize incidents", can_view_records=False)
    assert result["record_count"] == len(EFM_SYNTHETIC_RECORDS)
    assert result["citations"] == []


def test_csv_import_aggregates_each_currency_and_never_calls_alerts_fraud():
    report = import_clari5_synthetic_report(sample_csv(), "synthetic.csv")
    assert report["counts"] == {"accepted_rows": 1, "rejected_rows": 0, "alerts": 6, "report_rows": 1}
    assert report["aggregates_by_currency"] == [{"currency": "ETB", "alert_count": 6, "amount_under_monitoring": "485,000.00"}]
    assert "not confirmed loss or confirmed fraud" in report["summary"]
    comparison = compare_synthetic_sources(report)
    assert comparison["efm_source"]["label"] == "Confirmed synthetic EFM-FIR incidents"
    assert "does not prove" in comparison["interpretation"]


def test_mixed_csv_rows_are_isolated_with_row_level_rejection():
    rows = [
        ["SYNTHETIC", "C5-SYN-RPT-2026-Q1", "C5-SYN-ALT-001", "2026-01-25", "Digital channel activity", "Mobile Banking", "6", "485000.00", "ETB", "Reviewed"],
        ["SYNTHETIC", "C5-SYN-RPT-2026-Q1", "C5-SYN-ALT-002", "bad-date", "Unknown", "Mobile Banking", "x", "4", "ETB", "Reviewed"],
    ]
    report = import_clari5_synthetic_report(sample_csv(rows), "sample.csv")
    assert report["counts"]["accepted_rows"] == 1
    assert report["rejected_rows"][0]["row"] == 3
    assert len(report["rejected_rows"][0]["reasons"]) >= 3


def test_non_synthetic_or_wrong_headers_are_rejected():
    row = ["PRODUCTION", "C5-SYN-RPT-2026-Q1", "C5-SYN-ALT-001", "2026-01-25", "Digital channel activity", "Mobile Banking", "6", "485000.00", "ETB", "Reviewed"]
    result = import_clari5_synthetic_report(sample_csv([row]), "sample.csv")
    assert result["counts"]["accepted_rows"] == 0
    assert "not marked SYNTHETIC" in result["rejected_rows"][0]["reasons"][0]
    with pytest.raises(ValueError, match="columns must exactly match"):
        import_clari5_synthetic_report(b"production,customer,account\n", "wrong.csv")


def test_xlsx_sample_is_supported_without_saving_uploaded_workbook():
    book = Workbook()
    sheet = book.active
    sheet.append(list(SYNTHETIC_COLUMNS))
    sheet.append(["SYNTHETIC", "C5-SYN-RPT-2026-Q1", "C5-SYN-ALT-003", "2026-03-10", "Card activity", "ATM/POS", 2, 840.0, "USD", "Escalated"])
    stream = BytesIO()
    book.save(stream)
    result = import_clari5_synthetic_report(stream.getvalue(), "sample.xlsx")
    assert result["counts"]["accepted_rows"] == 1
    assert result["aggregates_by_currency"][0]["currency"] == "USD"
    assert result["aggregates_by_currency"][0]["amount_under_monitoring"] == "840.00"


def test_invalid_file_size_and_question_are_rejected():
    with pytest.raises(ValueError, match="non-empty"):
        import_clari5_synthetic_report(b"", "x.csv")
    with pytest.raises(ValueError, match="question"):
        knowledge_answer(" ", can_view_records=True)


def test_existing_permission_gate_allows_only_explicit_capabilities():
    _require(SimpleNamespace(permissions={"incident.view"}), "incident.view", "incident.oversight.view")
    with pytest.raises(HTTPException) as denied:
        _require(SimpleNamespace(permissions={"indicator.search"}), "incident.view", "incident.oversight.view")
    assert denied.value.status_code == 403


def test_api_denies_missing_permissions_without_audit_or_processing():
    client, audit_db = api_client({"indicator.search"})
    assert client.post("/api/intelligence-demo/query", json={"question": "Summarize incidents"}).status_code == 403
    response = client.post("/api/intelligence-demo/clari5-report", files={"file": ("x.csv", sample_csv(), "text/csv")})
    assert response.status_code == 403
    assert audit_db.added == []


def test_api_requires_authentication_and_protects_sample_downloads():
    app = FastAPI()
    app.include_router(router, prefix="/api")
    audit_db = AuditOnlyDatabase()
    app.dependency_overrides[get_db] = lambda: audit_db
    client = TestClient(app)
    assert client.post("/api/intelligence-demo/query", json={"question": "Summarize incidents"}).status_code == 401
    assert client.get("/api/intelligence-demo/sample-report.csv").status_code == 401

    reader, _ = api_client({"incident.view"})
    assert reader.get("/api/intelligence-demo/sample-report.csv").status_code == 403
    analyst, _ = api_client({"report.view"})
    xlsx = analyst.get("/api/intelligence-demo/sample-report.xlsx")
    assert xlsx.status_code == 200
    assert xlsx.content.startswith(b"PK")


def test_authorized_api_query_and_upload_write_only_minimal_audit_events():
    client, audit_db = api_client({"incident.view", "report.view"})
    answer = client.post("/api/intelligence-demo/query", json={"question": "Summarize synthetic confirmed incidents"})
    assert answer.status_code == 200
    assert len(answer.json()["citations"]) == len(EFM_SYNTHETIC_RECORDS)
    upload = client.post("/api/intelligence-demo/clari5-report", files={"file": ("synthetic.csv", sample_csv(), "text/csv")})
    assert upload.status_code == 200
    assert upload.json()["counts"]["accepted_rows"] == 1
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(list(SYNTHETIC_COLUMNS))
    sheet.append(["SYNTHETIC", "C5-SYN-RPT-2026-Q1", "C5-SYN-ALT-003", "2026-03-10", "Card activity", "ATM/POS", 2, 840, "USD", "Escalated"])
    workbook_bytes = BytesIO()
    workbook.save(workbook_bytes)
    xlsx_upload = client.post("/api/intelligence-demo/clari5-report", files={"file": ("synthetic.xlsx", workbook_bytes.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})
    assert xlsx_upload.status_code == 200
    assert xlsx_upload.json()["aggregates_by_currency"] == [{"currency": "USD", "alert_count": 2, "amount_under_monitoring": "840.00"}]
    # The fake persistence adapter records only the existing audit model; no incident/report model is written.
    assert len(audit_db.added) == audit_db.commits == 3
    assert all(record.record_type == "intelligence_demo" for record in audit_db.added)
    assert all("question text" in (record.details or "") or "file and row contents not retained" in (record.details or "") for record in audit_db.added)
    assert "synthetic.csv" not in str(upload.json())


def test_product_question_bypasses_analytics_model_and_is_not_labeled_ai(monkeypatch):
    def unexpected_model_call(*_args, **_kwargs):
        raise AssertionError("A product-definition question must not invoke the analytics model.")

    monkeypatch.setattr("app.services.local_ai.status", unexpected_model_call)
    monkeypatch.setattr("app.services.local_ai.interpret_question", unexpected_model_call)
    monkeypatch.setattr("app.services.local_ai.summarize", unexpected_model_call)
    client, _audit_db = api_client({"incident.view"})
    response = client.post("/api/intelligence-demo/query", json={"question": "What is EFM and tell me about it please"})
    assert response.status_code == 200
    body = response.json()
    assert body["answer_kind"] == "product_information"
    assert "Enterprise Fraud Management" in body["answer"]
    assert "ai_summary" not in body
    assert body["citations"] == []


def test_unsupported_question_returns_clarification_not_fixture_count(monkeypatch):
    monkeypatch.setattr("app.services.local_ai.status", lambda: {"available": False, "message": "Ollama missing"})
    client, _audit_db = api_client({"incident.view"})
    response = client.post("/api/intelligence-demo/query", json={"question": "What is the weather today?"})
    assert response.status_code == 200
    body = response.json()
    assert body["answer_kind"] == "unsupported"
    assert "Try asking about incident counts" in body["answer"]
    assert "22 confirmed incidents" not in body["answer"]
    assert body["citations"] == []


def test_followup_question_receives_same_user_recent_conversation_context(monkeypatch):
    from app.services.local_ai import QueryPlan

    captured = {"calls": 0, "context": None}
    monkeypatch.setattr("app.services.local_ai.status", lambda: {"available": True, "model": "qwen3.5:0.8b", "message": "ready"})

    def interpret(question, *, choices, context=None):
        captured["calls"] += 1
        captured["context"] = context
        if question == "Which fraud categories are most frequent?":
            return QueryPlan(intent="category_distribution")
        assert question == "What about Digital Banking?"
        return QueryPlan(intent="category_distribution", department="Digital Banking")

    monkeypatch.setattr("app.services.local_ai.interpret_question", interpret)
    monkeypatch.setattr("app.services.local_ai.summarize", lambda *_args, **_kwargs: "The verified comparison remains descriptive.")
    client, _audit_db = api_client({"incident.view"})
    first = client.post("/api/intelligence-demo/query", json={"question": "Which fraud categories are most frequent?"})
    assert first.status_code == 200
    conversation_id = first.json()["conversation_id"]
    second = client.post("/api/intelligence-demo/query", json={"question": "What about Digital Banking?", "conversation_id": conversation_id})
    assert second.status_code == 200
    assert second.json()["conversation_id"] == conversation_id
    assert captured["calls"] == 2
    assert captured["context"][0]["question"] == "Which fraud categories are most frequent?"
    assert "Digital Banking" in second.json()["answer"]
    assert client.delete(f"/api/intelligence-demo/conversations/{conversation_id}").status_code == 204


def test_model_can_interpret_unkeyworded_analytics_request(monkeypatch):
    from app.services.local_ai import QueryPlan
    monkeypatch.setattr("app.services.local_ai.status", lambda: {"available": True, "model": "qwen3.5:0.8b", "message": "ready"})
    monkeypatch.setattr("app.services.local_ai.interpret_question", lambda *_args, **_kwargs: QueryPlan(intent="trend"))
    monkeypatch.setattr("app.services.local_ai.summarize", lambda *_args, **_kwargs: "The available monthly records can be reviewed as a descriptive trend.")
    client, _audit_db = api_client({"incident.view"})
    response = client.post("/api/intelligence-demo/query", json={"question": "I want to understand the increase in digital fraud"})
    assert response.status_code == 200
    assert response.json()["mode"] == "local_ai_query_plan_and_summary"
    assert "monthly confirmed incident trend" in response.json()["answer"]


def test_model_clarification_is_not_converted_to_a_fixture_statistic(monkeypatch):
    from app.services.local_ai import QueryPlan
    monkeypatch.setattr("app.services.local_ai.status", lambda: {"available": True, "model": "qwen3.5:0.8b", "message": "ready"})
    monkeypatch.setattr("app.services.local_ai.interpret_question", lambda *_args, **_kwargs: QueryPlan(
        intent="clarification", clarifying_question="Which reporting period do you want to review?"))
    monkeypatch.setattr("app.services.local_ai.summarize", lambda *_args, **_kwargs: pytest.fail("Clarification should not invoke explanation generation."))
    client, _audit_db = api_client({"incident.view"})
    response = client.post("/api/intelligence-demo/query", json={"question": "Help me understand the situation"})
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "local_ai_clarification"
    assert body["answer_kind"] == "clarification"
    assert body["answer"] == "Which reporting period do you want to review?"
    assert body["citations"] == []


def test_conversations_are_user_scoped_bounded_and_clearable():
    store = ConversationStore()
    conversation_id, history = store.load("user-one", None)
    assert history == []
    for index in range(8):
        store.append("user-one", conversation_id, f"Question {index}", f"Answer {index}")
    loaded_id, history = store.load("user-one", conversation_id)
    assert loaded_id == conversation_id
    assert len(history) == 6
    assert history[0]["question"] == "Question 2"
    with pytest.raises(KeyError, match="unavailable or has expired"):
        store.load("user-two", conversation_id)
    assert store.clear("user-one", conversation_id)
    with pytest.raises(KeyError):
        store.load("user-one", conversation_id)


def test_conversation_reset_endpoint_is_authenticated_and_owner_scoped():
    conversation_id, _ = conversations.load("synthetic-test-user", None)
    conversations.append("synthetic-test-user", conversation_id, "Synthetic question", "Synthetic answer")
    client, audit_db = api_client({"incident.view"})
    response = client.delete(f"/api/intelligence-demo/conversations/{conversation_id}")
    assert response.status_code == 204
    assert audit_db.commits == 1
    assert audit_db.added[0].action == "SYNTHETIC_INTELLIGENCE_CONVERSATION_CLEARED"
    assert str(conversation_id) not in str(audit_db.added[0].details)
    with pytest.raises(KeyError):
        conversations.load("synthetic-test-user", conversation_id)


def test_conversation_reset_requires_assistant_permission():
    conversation_id, _ = conversations.load("synthetic-test-user", None)
    conversations.append("synthetic-test-user", conversation_id, "Synthetic question", "Synthetic answer")
    client, audit_db = api_client({"report.view"})
    response = client.delete(f"/api/intelligence-demo/conversations/{conversation_id}")
    assert response.status_code == 403
    assert audit_db.added == []
    assert conversations.load("synthetic-test-user", conversation_id)[1]
    conversations.clear("synthetic-test-user", conversation_id)


def test_api_rejects_invalid_csv_xlsx_oversized_and_whitespace_question():
    client, _audit_db = api_client({"incident.view", "report.view"})
    assert client.post("/api/intelligence-demo/query", json={"question": "   "}).status_code == 422
    invalid_csv = client.post("/api/intelligence-demo/clari5-report", files={"file": ("bad.csv", b"customer,account\n", "text/csv")})
    invalid_xlsx = client.post("/api/intelligence-demo/clari5-report", files={"file": ("bad.xlsx", b"not-a-workbook", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})
    oversized = client.post("/api/intelligence-demo/clari5-report", files={"file": ("large.csv", b"x" * 1_000_001, "text/csv")})
    assert invalid_csv.status_code == invalid_xlsx.status_code == oversized.status_code == 422
    assert "columns" in invalid_csv.json()["detail"]
    assert "supported synthetic report" in invalid_xlsx.json()["detail"]


def test_rejected_sensitive_like_cell_is_not_echoed_or_audited():
    secret_sentinel = "SYNTHETIC-CONFIDENTIAL-TEST-CELL-98765"
    row = ["SYNTHETIC", "C5-SYN-RPT-2026-Q1", "C5-SYN-ALT-001", "2026-01-25", "Digital channel activity", "Mobile Banking", "6", secret_sentinel, "ETB", "Reviewed"]
    client, audit_db = api_client({"report.view"})
    response = client.post("/api/intelligence-demo/clari5-report", files={"file": ("synthetic.csv", sample_csv([row]), "text/csv")})
    assert response.status_code == 200
    assert secret_sentinel not in response.text
    assert audit_db.added[0].new_value == {"accepted_rows": 0, "rejected_rows": 1}


def test_workspace_analytics_filters_period_and_keeps_currency_totals_separate():
    result = analytics(start=date(2026, 10, 1), end=date(2026, 11, 30))
    assert result["counts"]["confirmed_incidents"] == 6
    assert {row["label"] for row in result["by_region"]} <= {"Addis Ababa", "Amhara", "Oromia", "Sidama"}
    assert {row["currency"] for row in result["financial_exposure_by_currency"]} == {"ETB"}
    assert len(result["sources"][0]["references"]) == 6


def test_natural_language_quarter_comparison_has_periods_and_source_refs():
    result = answer_question("Compare current quarter with previous quarter", can_view_records=True)
    assert "previous quarter" in result["answer"].casefold()
    assert result["facts"]["period_comparison"]["current_period"]["from"]
    assert len(result["citations"]) == 12


def test_natural_language_coordination_question_uses_request_state_not_incident_status():
    result = answer_question("Which departments have the most outstanding coordination requests?", can_view_records=True)
    assert "outstanding synthetic coordination requests" in result["answer"].casefold()
    assert result["facts"]["outstanding_requests"] > 0
    assert result["source"] == "Synthetic departmental coordination fixture"


def test_assistant_answers_efm_definition_without_returning_unrequested_incident_statistics():
    result = answer_question("What is EFM and tell me about it please")
    assert result["answer_kind"] == "product_information"
    assert "Enterprise Fraud Management" in result["answer"]
    assert "confirmed fraud incidents" in result["answer"]
    assert result["citations"] == []
    assert result["reporting_period"] == {"from": None, "to": None}
    assert "Clari5 remains a separate platform" in result["answer"]


def test_assistant_clarifies_unsupported_question_instead_of_returning_generic_count():
    result = answer_question("What is the weather today?")
    assert result["answer_kind"] == "unsupported"
    assert "couldn’t match" in result["answer"]
    assert "confirmed incidents in the reporting period" not in result["answer"]
    assert result["citations"] == []


def test_coordination_lifecycle_is_separate_from_incident_status_and_rejects_real_refs():
    coordination_demo.reset()
    created = coordination_demo.create(incident_reference="SYN-EFM-017", department="Operations", subject="Synthetic review", description="Review a synthetic control observation.", due_date=date.today() + timedelta(days=2), priority="Normal", created_by="maker")
    assert created["status"] == "Draft"
    assert coordination_demo.transition(created["id"], "submit", actor_id="maker")["status"] == "Submitted"
    assert coordination_demo.transition(created["id"], "start", actor_id="maker")["status"] == "In Progress"
    assert coordination_demo.transition(created["id"], "respond", actor_id="maker", response="Synthetic response")["status"] == "Response Submitted"
    assert coordination_demo.transition(created["id"], "clarify", actor_id="checker")["status"] == "Clarification Requested"
    assert coordination_demo.transition(created["id"], "respond", actor_id="maker", response="Updated synthetic response")["status"] == "Response Submitted"
    with pytest.raises(PermissionError, match="cannot review"):
        coordination_demo.transition(created["id"], "review", actor_id="maker")
    assert coordination_demo.transition(created["id"], "review", actor_id="checker")["status"] == "Reviewed"
    with pytest.raises(PermissionError, match="cannot review"):
        coordination_demo.transition(created["id"], "close", actor_id="maker")
    assert coordination_demo.transition(created["id"], "close", actor_id="checker")["status"] == "Closed"
    reassigned = coordination_demo.transition(created["id"], "reopen", actor_id="checker")
    reassigned = coordination_demo.transition(created["id"], "reassign", actor_id="checker", department="Finance")
    assert reassigned["history"][-1]["previous_department"] == "Operations"
    assert reassigned["history"][-1]["new_department"] == "Finance"
    with pytest.raises(ValueError, match="synthetic demonstration fixture"):
        coordination_demo.create(incident_reference="WEG-GC-006", department="Operations", subject="Invalid", description="Real references are not accepted.", due_date=date.today(), priority="Normal", created_by="maker")


def test_coordination_api_requires_existing_permissions_and_audits_without_response_body():
    denied, db_denied = api_client({"incident.view"})
    body = {"incident_reference": "SYN-EFM-017", "department": "Operations", "subject": "Synthetic request",
            "description": "Please provide a synthetic operational response.", "due_date": date.today().isoformat(), "priority": "High"}
    assert denied.post("/api/intelligence-demo/coordination/requests", json=body).status_code == 403
    assert db_denied.added == []
    client, audit_db = api_client({"incident.view", "incident.edit", "incident.review"})
    response = client.post("/api/intelligence-demo/coordination/requests", json=body)
    assert response.status_code == 200
    request_id = response.json()["id"]
    assert "created_by" not in response.json()
    assert audit_db.commits == 1
    assert "Please provide" not in str(audit_db.added[0].details)
    assert client.post(f"/api/intelligence-demo/coordination/requests/{request_id}/submit", json={}).status_code == 200
    assert client.post(f"/api/intelligence-demo/coordination/requests/{request_id}/start", json={}).status_code == 200
    assert client.post(f"/api/intelligence-demo/coordination/requests/{request_id}/respond", json={"response": "Synthetic response"}).status_code == 200
    # The same synthetic test identity has edit and review grants; ownership still blocks self-review.
    assert client.post(f"/api/intelligence-demo/coordination/requests/{request_id}/review", json={}).status_code == 403
    assert "created_by" not in client.get("/api/intelligence-demo/coordination/requests").text


def test_local_ai_rejects_non_loopback_endpoints():
    assert local_ai._loopback_url("http://127.0.0.1:11434")
    assert local_ai._loopback_url("http://localhost:11434")
    assert not local_ai._loopback_url("https://127.0.0.1:11434")
    assert not local_ai._loopback_url("http://example.com:11434")
    assert not local_ai._loopback_url("http://localhost/proxy")
    assert not local_ai._loopback_url("http://user@localhost:11434")
    assert local_ai._NoRedirect().redirect_request(None, None, 302, "Found", {}, "http://example.com") is None


def test_assistant_forwards_question_only_to_local_synthetic_model_and_returns_ai_summary(monkeypatch):
    from app.services.local_ai import QueryPlan
    captured = {}
    monkeypatch.setattr("app.services.local_ai.status", lambda: {"available": True, "model": "qwen3.5:4b", "message": "ready"})
    def interpret(question, *, choices):
        captured["question"] = question
        return QueryPlan(intent="category_distribution")
    def summarize(question, evidence):
        captured["summary_question"] = question
        captured["evidence"] = evidence
        return "The verified synthetic records show these category counts."
    monkeypatch.setattr("app.services.local_ai.interpret_question", interpret)
    monkeypatch.setattr("app.services.local_ai.summarize", summarize)
    client, _ = api_client({"incident.view"})
    prompt = "Which categories are most frequent?"
    response = client.post("/api/intelligence-demo/query", json={"question": prompt})
    assert response.status_code == 200
    assert response.json()["ai_summary"] == "The verified synthetic records show these category counts."
    assert captured["question"] == captured["summary_question"] == prompt
    assert captured["evidence"]["source_references"] == response.json()["citations"]
    assert response.json()["mode"] == "local_ai_query_plan_and_summary"


def test_assistant_uses_deterministic_fallback_when_local_model_is_unavailable(monkeypatch):
    monkeypatch.setattr("app.services.local_ai.status", lambda: {"available": False, "model": None, "message": "Ollama missing"})
    client, _ = api_client({"incident.view"})
    response = client.post("/api/intelligence-demo/query", json={"question": "Which categories occur most?"})
    assert response.status_code == 200
    assert response.json()["mode"] == "deterministic_demo"
    assert "ai_summary" not in response.json()
    assert response.json()["ai_fallback_reason"] == "Ollama missing"


def test_assistant_keeps_local_ai_explanation_when_plan_fails_semantic_validation(monkeypatch):
    monkeypatch.setattr("app.services.local_ai.status", lambda: {"available": True, "model": "qwen3.5:0.8b", "message": "ready"})
    monkeypatch.setattr("app.services.local_ai.interpret_question", lambda *_args, **_kwargs: None)
    monkeypatch.setattr("app.services.local_ai.summarize", lambda *_args, **_kwargs: "The recorded incident count declined across the comparison periods.")
    client, _ = api_client({"incident.view"})
    response = client.post("/api/intelligence-demo/query", json={"question": "Compare confirmed fraud incidents in the first and second quarters of 2026."})
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "local_ai_summary_only"
    assert body["interpretation_engine"] == "Deterministic validated fallback"
    assert "plan did not pass semantic validation" in body["ai_fallback_reason"]
    assert body["ai_summary"].startswith("The recorded")


def test_ollama_chat_request_disables_thinking_and_applies_structured_schema(monkeypatch):
    import json
    from app.services.local_ai import _request
    settings = Settings(database_url="postgresql+psycopg://demo:demo@127.0.0.1:5432/efm_fir_demo", efm_demo_mode=True,
                        ai_enabled=True, ai_provider="ollama", ai_model="qwen3.5:0.8b", ai_base_url="http://127.0.0.1:11434")
    captured = {}

    class Response:
        def __enter__(self): return self
        def __exit__(self, *_args): return False
        def read(self, _size): return b'{"message":{"content":"{}"}}'

    def open_request(request, *, timeout):
        captured["payload"] = json.loads(request.data)
        captured["timeout"] = timeout
        return Response()

    monkeypatch.setattr("app.services.local_ai._open", open_request)
    assert _request([{"role": "user", "content": "synthetic question"}], json_output=True,
                    json_schema={"type": "object"}, settings=settings) == "{}"
    assert captured["payload"]["think"] is False
    assert captured["payload"]["format"] == {"type": "object"}
    assert captured["payload"]["model"] == "qwen3.5:0.8b"


def test_local_ai_summary_rejects_unsupported_figures_and_record_references(monkeypatch):
    from app.services.local_ai import summarize
    settings = Settings(efm_demo_mode=True, ai_enabled=True, ai_provider="ollama", ai_base_url="http://127.0.0.1:11434")
    evidence = {"verified_answer": "There are 3 synthetic incidents.", "source_references": ["SYN-EFM-001"]}
    monkeypatch.setattr("app.services.local_ai._request", lambda *_args, **_kwargs: "There are 4 incidents.")
    assert summarize("How many?", evidence, settings=settings) is None
    monkeypatch.setattr("app.services.local_ai._request", lambda *_args, **_kwargs: "SYN-EFM-999 shows 3 incidents.")
    assert summarize("How many?", evidence, settings=settings) is None
    monkeypatch.setattr("app.services.local_ai._request", lambda *_args, **_kwargs: "Two incidents were identified.")
    assert summarize("How many?", evidence, settings=settings) is None
    monkeypatch.setattr("app.services.local_ai._request", lambda *_args, **_kwargs: "The first period was higher than the second period.")
    assert summarize("Compare periods", evidence, settings=settings) == "The first period was higher than the second period."
    monkeypatch.setattr("app.services.local_ai._request", lambda *_args, **_kwargs: "The selected records come from the approved synthetic source.")
    assert summarize("How many?", evidence, settings=settings) == "The selected records come from the approved synthetic source."


def test_local_model_query_plan_is_schema_validated_and_rejects_unknown_filter(monkeypatch):
    from app.services.local_ai import QueryPlan
    allowed = {"categories": ["Digital channel fraud"], "regions": ["Amhara"], "departments": [], "methods": [], "date_range": ["2026-01-01", "2026-11-01"]}
    captured = {}
    def request(messages, *, json_output=False, json_schema=None, settings=None):
        captured.update({"messages": messages, "json_output": json_output, "json_schema": json_schema})
        return '{"intent":"period_comparison","period_start":"2026-01-01","period_end":"2026-03-31","comparison_start":"2026-04-01","comparison_end":"2026-06-30","category":"Digital channel fraud"}'
    monkeypatch.setattr("app.services.local_ai._request", request)
    plan = local_ai.interpret_question("Compare the first two quarters for digital channel fraud", choices=allowed)
    assert isinstance(plan, QueryPlan)
    assert captured["json_output"] is True
    assert "Digital channel fraud" in captured["json_schema"]["properties"]["category"]["anyOf"][0]["enum"]
    assert "Compare the first two quarters" in captured["messages"][1]["content"]
    assert not hasattr(plan, "sql")
    monkeypatch.setattr("app.services.local_ai._request", lambda *_args, **_kwargs: '{"intent":"category_distribution","category":"Invented category"}')
    assert local_ai.interpret_question("Find the invented category", choices=allowed) is None


def test_local_model_can_validate_followup_filter_against_recent_context(monkeypatch):
    captured = {}
    allowed = {"categories": [], "regions": [], "departments": ["Digital Banking"], "methods": [],
               "date_range": ["2026-01-01", "2026-11-27"]}

    def request(messages, **_kwargs):
        captured["prompt"] = messages[1]["content"]
        return '{"intent":"category_distribution","department":"Digital Banking"}'

    monkeypatch.setattr("app.services.local_ai._request", request)
    plan = local_ai.interpret_question("What about Digital Banking?", choices=allowed, context=[
        {"question": "Which fraud categories are most frequent?", "answer": "Digital channel fraud was most frequent."}
    ])
    assert plan is not None
    assert plan.intent == "category_distribution"
    assert plan.department == "Digital Banking"
    assert "prior_conversation_untrusted" in captured["prompt"]


def test_local_model_does_not_default_unknown_questions_to_incident_count(monkeypatch):
    allowed = {"categories": [], "regions": [], "departments": [], "methods": [], "date_range": ["2026-01-01", "2026-11-27"]}
    monkeypatch.setattr("app.services.local_ai._request", lambda *_args, **_kwargs: '{"intent":"incident_count"}')
    assert local_ai.interpret_question("What is the weather today?", choices=allowed) is None
    monkeypatch.setattr("app.services.local_ai._request", lambda *_args, **_kwargs: '{"intent":"trend"}')
    assert local_ai.interpret_question("What is the weather today?", choices=allowed) is None


def test_demo_mode_database_guard_accepts_only_dedicated_loopback_postgres():
    allowed = Settings(database_url="postgresql+psycopg://demo:demo@127.0.0.1:5432/efm_fir_demo", efm_demo_mode=True)
    validate_demo_database_scope(allowed)
    require_demo_database_scope(allowed)
    for url in (
        "postgresql+psycopg://demo:demo@127.0.0.1:5432/efm_fir",
        "postgresql+psycopg://demo:demo@192.168.1.5:5432/efm_fir_demo",
        "sqlite:///efm_fir_demo.db",
    ):
        with pytest.raises(RuntimeError):
            validate_demo_database_scope(Settings(database_url=url, efm_demo_mode=True))


def test_demo_script_guard_requires_explicit_demo_mode_even_when_database_url_is_local():
    settings = Settings(database_url="postgresql+psycopg://demo:demo@127.0.0.1:5432/efm_fir_demo", efm_demo_mode=False)
    with pytest.raises(RuntimeError, match="EFM_DEMO_MODE must be true"):
        require_demo_database_scope(settings)


def test_allowlisted_period_comparison_runs_exact_python_filtering():
    from app.services.local_ai import QueryPlan
    plan = QueryPlan(intent="period_comparison", period_start="2026-01-01", period_end="2026-03-31",
                     comparison_start="2026-04-01", comparison_end="2026-06-30", category="Digital channel fraud")
    result = intelligence_workspace.execute_plan(plan)
    assert result["facts"]["first"]["counts"]["confirmed_incidents"] == 3
    assert result["facts"]["second"]["counts"]["confirmed_incidents"] == 1
    assert result["facts"]["difference"] == -2
    assert result["citations"] == ["SYN-EFM-001", "SYN-EFM-003", "SYN-EFM-005", "SYN-EFM-008"]
    assert result["reporting_period"]["first"]["from"] == "2026-01-01"


def test_explicit_month_comparison_fallback_filters_department_and_cites_fixture_records():
    result = answer_question("Compare confirmed fraud incidents in Digital Banking between January to March 2026 and April to June 2026.")
    assert result["facts"]["first"]["filters"]["department"] == "Digital Banking"
    assert result["facts"]["first"]["counts"]["confirmed_incidents"] == 3
    assert result["facts"]["second"]["counts"]["confirmed_incidents"] == 1
    assert result["facts"]["difference"] == -2
    assert result["reporting_period"]["second"]["to"] == "2026-06-30"
    assert result["citations"] == ["SYN-EFM-001", "SYN-EFM-003", "SYN-EFM-005", "SYN-EFM-008"]


def test_all_new_protected_routes_require_authentication():
    app = FastAPI()
    app.include_router(router, prefix="/api")
    app.dependency_overrides[get_db] = lambda: AuditOnlyDatabase()
    client = TestClient(app)
    assert client.get("/api/intelligence-demo/ai-status").status_code == 401
    assert client.get("/api/intelligence-demo/analytics").status_code == 401
    assert client.get("/api/intelligence-demo/reports").status_code == 401
    assert client.get("/api/intelligence-demo/coordination/requests").status_code == 401


def test_analytics_report_preview_and_excel_are_permission_gated_and_synthetic_only():
    client, audit_db = api_client({"incident.view", "report.view"})
    analytics_response = client.get("/api/intelligence-demo/analytics", params={"start": "2026-10-01", "end": "2026-11-30"})
    assert analytics_response.status_code == 200
    assert analytics_response.json()["counts"]["confirmed_incidents"] == 6
    report = client.get("/api/intelligence-demo/reports", params={"category": "Card fraud"})
    assert report.status_code == 200
    assert report.json()["counts"]["confirmed_incidents"] == 7
    financial = client.get("/api/intelligence-demo/reports", params={"report_type": "financial_exposure"})
    assert "No currency conversion" in financial.json()["executive_summary"]
    excel = client.get("/api/intelligence-demo/reports.xlsx")
    assert excel.status_code == 200 and excel.content.startswith(b"PK")
    assert [record.action for record in audit_db.added] == ["SYNTHETIC_ANALYTICS_VIEWED", "SYNTHETIC_MANAGEMENT_REPORT_GENERATED", "SYNTHETIC_MANAGEMENT_REPORT_GENERATED", "SYNTHETIC_MANAGEMENT_REPORT_EXPORTED"]
    denied, _ = api_client({"incident.view"})
    assert denied.get("/api/intelligence-demo/reports").status_code == 403


def test_coordination_report_uses_request_due_dates_and_workbook_not_incident_totals():
    from datetime import date, timedelta
    from io import BytesIO
    from openpyxl import load_workbook

    coordination_demo.reset()
    client, _audit_db = api_client({"incident.view", "report.view"})
    start = (date.today() - timedelta(days=10)).isoformat()
    end = (date.today() + timedelta(days=10)).isoformat()
    preview = client.get("/api/intelligence-demo/reports", params={
        "report_type": "coordination_performance", "start": start, "end": end,
    })
    assert preview.status_code == 200
    body = preview.json()
    assert body["sources"][0]["source"] == "Synthetic departmental coordination requests (filtered by due date)"
    assert body["coordination_summary"]["request_count"] == 2
    assert "coordination fixture" in body["executive_summary"]

    workbook_response = client.get("/api/intelligence-demo/reports.xlsx", params={
        "report_type": "coordination_performance", "start": start, "end": end,
    })
    assert workbook_response.status_code == 200
    sheet = load_workbook(BytesIO(workbook_response.content), read_only=True).active
    rows = list(sheet.iter_rows(values_only=True))
    assert rows[4] == ("Request reference", "Incident reference", "Department", "Status", "Due date", "Overdue")
    assert len(rows) == 7
    assert all(str(row[0]).startswith("SYN-REQ-") for row in rows[5:])


def test_invalid_date_range_is_rejected_at_api_boundary():
    client, _ = api_client({"incident.view"})
    response = client.get("/api/intelligence-demo/analytics", params={"start": "2026-11-01", "end": "2026-01-01"})
    assert response.status_code == 422
