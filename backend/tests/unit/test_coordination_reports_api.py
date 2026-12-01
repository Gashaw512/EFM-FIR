from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.deps import AuthContext
from app.api.reports import router
from app.db.session import get_db
from app.schemas.coordination import CoordinationSummaryOut


@pytest.mark.parametrize("permissions", [
    {"export.records", "coordination.request.view"},
    {"export.records", "report.view"},
])
def test_coordination_report_requires_report_export_and_request_view(permissions):
    app = FastAPI()
    app.include_router(router, prefix="/api")
    from app.api.deps import get_auth_context
    app.dependency_overrides[get_auth_context] = lambda: AuthContext(
        user=SimpleNamespace(id=uuid4()), permissions=permissions, jti="synthetic-report-test",
        token_expires_at=datetime.now(UTC), user_category="EFM",
    )
    app.dependency_overrides[get_db] = lambda: object()

    response = TestClient(app).get("/api/reports/coordination.csv")

    assert response.status_code == 403


def test_coordination_report_includes_period_and_generation_time(monkeypatch):
    from app.api.deps import get_auth_context
    from app.api import reports as reports_api
    from app.services import coordination as coordination_service

    generated = datetime(2026, 11, 30, 9, 15, tzinfo=UTC)
    summary = CoordinationSummaryOut(
        generated_at=generated, period_start=None, period_end=None, request_count=2,
        incident_count=1, open_request_count=1, overdue_request_count=0,
        awaiting_department_response_count=1, awaiting_efm_review_count=0,
        clarification_count=0, closed_request_count=1, reassigned_request_count=0,
        average_first_response_days="1.50", average_closure_days="3.00", by_department=[],
    )
    app = FastAPI()
    app.include_router(router, prefix="/api")
    app.dependency_overrides[get_auth_context] = lambda: AuthContext(
        user=SimpleNamespace(id=uuid4()),
        permissions={"export.records", "report.view", "coordination.request.view"},
        jti="synthetic-report-test", token_expires_at=datetime.now(UTC), user_category="EFM",
    )

    class Session:
        def commit(self):
            pass

    app.dependency_overrides[get_db] = Session
    monkeypatch.setattr(coordination_service, "coordination_summary", lambda *args, **kwargs: summary)
    monkeypatch.setattr(reports_api, "record_audit", lambda *args, **kwargs: None)

    response = TestClient(app).get("/api/reports/coordination.csv")

    assert response.status_code == 200
    assert response.headers["x-report-generated-at"] == generated.isoformat()
    assert "Requests created within this period" in response.text
    assert "Distinct linked incidents" in response.text
    assert "Average first response" in response.text
