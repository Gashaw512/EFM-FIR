"""Exercise one live Ollama-backed synthetic question through the FastAPI route.

Run only with EFM_DEMO_MODE=true, an exact loopback efm_fir_demo DATABASE_URL,
AI_ENABLED=true, and an installed loopback Ollama model. No database connection
is made: the route's audit DB and authenticated principal are test doubles.
"""
from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.deps import AuthContext, get_auth_context
from app.api.intelligence_demo import router
from app.core.config import get_settings, validate_demo_database_scope
from app.db.session import get_db
from app.services import local_ai


class _AuditSink:
    def add(self, _record) -> None:
        pass

    def commit(self) -> None:
        pass


def main() -> int:
    settings = get_settings()
    validate_demo_database_scope(settings)
    if not settings.ai_enabled:
        raise SystemExit("AI_ENABLED must be true for this live model verification.")
    model_status = local_ai.status(settings)
    if not model_status["available"]:
        raise SystemExit("Configured Ollama/model is unavailable: " + model_status["message"])

    app = FastAPI()
    app.include_router(router, prefix="/api")
    user = SimpleNamespace(id=uuid4())
    context = AuthContext(user=user, permissions={"incident.view"}, jti="synthetic-verification", token_expires_at=None)
    app.dependency_overrides[get_auth_context] = lambda: context
    app.dependency_overrides[get_db] = _AuditSink

    question = (
        "Compare confirmed fraud incidents in Digital Banking between January to March 2026 "
        "and April to June 2026 and explain the major change."
    )
    with TestClient(app) as client:
        response = client.post("/api/intelligence-demo/query", json={"question": question})
    if response.status_code != 200:
        raise SystemExit(f"FastAPI synthetic query returned HTTP {response.status_code}.")
    result = response.json()
    expected_citations = {"SYN-EFM-001", "SYN-EFM-003", "SYN-EFM-005", "SYN-EFM-008"}
    checks = {
        "actual_model": result.get("mode") in {"local_ai_summary_only", "local_ai_query_plan_and_summary"}
        and settings.ai_model in result.get("mode_label", ""),
        "periods": result.get("reporting_period", {}).get("first", {}).get("from") == "2026-01-01"
        and result.get("reporting_period", {}).get("second", {}).get("from") == "2026-04-01",
        "python_counts": result.get("facts", {}).get("first", {}).get("counts", {}).get("confirmed_incidents") == 3
        and result.get("facts", {}).get("second", {}).get("counts", {}).get("confirmed_incidents") == 1,
        "authorized_fixture_references": set(result.get("citations", [])) == expected_citations,
        "ai_explanation": bool(result.get("ai_summary")),
        "no_numeric_or_reference_claims_in_ai_text": not any(char.isdigit() for char in result.get("ai_summary", ""))
        and not any(reference in result.get("ai_summary", "") for reference in expected_citations),
    }
    for name, passed in checks.items():
        print(("PASS" if passed else "FAIL") + " " + name)
    print("Model:", settings.ai_model)
    print("Mode:", result.get("mode_label", "unavailable"))
    print("Verified result:", result.get("answer", "unavailable"))
    print("Source references:", ", ".join(result.get("citations", [])))
    print("AI explanation:", result.get("ai_summary", "unavailable"))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
