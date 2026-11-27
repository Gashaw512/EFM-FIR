"""Run the synthetic assistant evaluation set against an existing loopback Ollama model.

This script never connects to PostgreSQL, loads records, installs a model or calls
an external provider. It measures plan quality only; deterministic-result accuracy
is covered by the workspace unit tests.
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from app.core.config import Settings
from app.services.intelligence_capabilities import CAPABILITIES, available_capabilities, business_semantics
from app.services.intelligence_conversations import ConversationContext
from app.services.business_time import business_date
from app.services.intelligence_demo import EFM_SYNTHETIC_RECORDS
from app.services import intelligence_workspace
from app.services.ai_providers import MIN_FREE_MEMORY_BYTES, available_memory_bytes
from app.services.local_ai import capture_execution, interpret_contextual_question, status


ROOT = Path(__file__).resolve().parents[2]
CASES = ROOT / "tests" / "fixtures" / "intelligence_evaluation_cases.json"


def make_context(case: dict) -> ConversationContext | None:
    value = case.get("context")
    if not value:
        return None
    now = datetime.now(UTC)
    return ConversationContext(
        conversation_id=uuid4(), current_objective=value.get("current_objective"),
        previous_question=value.get("previous_question"),
        assistant_response_summary=value.get("assistant_response_summary"),
        active_capability=value.get("active_capability"), active_filters=value.get("active_filters", {}),
        selected_category=value.get("active_filters", {}).get("category"),
        selected_region=value.get("active_filters", {}).get("region"),
        created_at=now, updated_at=now, expires_at=now + timedelta(minutes=30),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="qwen3.5:0.8b")
    parser.add_argument("--base-url", default="http://127.0.0.1:11434")
    parser.add_argument("--min-free-gib", type=float, default=2.0)
    parser.add_argument("--max-cases", type=int, default=0, help="Optional smoke subset; 0 runs the full set")
    parser.add_argument("--output", type=Path, help="Optional file for the synthetic evaluation report JSON")
    args = parser.parse_args()

    settings = Settings(database_url="postgresql+psycopg://synthetic:synthetic@127.0.0.1:5432/efm_fir_demo",
                        efm_demo_mode=True, ai_enabled=True, ai_provider="ollama", ai_model=args.model,
                        ai_base_url=args.base_url, business_timezone="Africa/Addis_Ababa")
    free_bytes = available_memory_bytes()
    required_bytes = max(MIN_FREE_MEMORY_BYTES, int(args.min_free_gib * (1024 ** 3)))
    if free_bytes is None or free_bytes < required_bytes:
        available = None if free_bytes is None else round(free_bytes / (1024 ** 3), 2)
        print(json.dumps({"status": "not_run", "reason": "Local memory preflight did not meet the safe threshold.",
                          "available_memory_gib": available, "required_free_memory_gib": round(required_bytes / (1024 ** 3), 2),
                          "model": args.model}, indent=2))
        return 2
    model_status = status(settings)
    if not model_status["available"]:
        print(json.dumps({"status": "not_run", "reason": model_status["message"], "model": args.model}, indent=2))
        return 2

    fixture = json.loads(CASES.read_text(encoding="utf-8"))
    cases = fixture["cases"][:args.max_cases] if args.max_cases else fixture["cases"]
    records = EFM_SYNTHETIC_RECORDS
    values = {
        "date_range": [min(row["date"] for row in records).isoformat(), max(row["date"] for row in records).isoformat()],
        "categories": sorted({row["category"] for row in records}),
        "regions": sorted({row["region"] for row in records}),
        "departments": sorted({row["department"] for row in records}),
        "methods": sorted({row["method"] for row in records}),
    }
    results = []
    for case in cases:
        permissions = set(case.get("permissions", ["incident.view"]))
        capabilities = [item.key for item in available_capabilities(permissions, "isolated_demonstration")]
        choices = {**values, "capabilities": capabilities,
                   "business_semantics": business_semantics(permissions, "isolated_demonstration", choices=values)}
        start = time.perf_counter()
        with capture_execution() as local_ai_trace:
            plan = interpret_contextual_question(case["question"], choices=choices,
                                                 context=make_context(case), settings=settings)
        latency = round((time.perf_counter() - start) * 1000, 1)
        expected = case["expected"]
        actual_ops = [] if plan is None else [operation.intent for operation in (plan.operations or [plan.parameters])]
        actual_filters = {} if plan is None else {key: getattr(plan.parameters, key) for key in ("category", "region", "department", "method") if getattr(plan.parameters, key)}
        proposal = local_ai_trace.proposal
        expected_ops = expected.get("operations", [])
        expected_filters = expected.get("filters", {})
        proposal_correct = False
        if proposal is not None:
            expected_clarification = expected.get("clarification", False)
            if expected_clarification:
                proposal_correct = proposal.get("clarification_required") is True and proposal.get("capability") == "clarification"
            elif expected.get("plan", False):
                proposal_correct = (
                    proposal.get("operations") == expected_ops
                    and proposal.get("filters") == expected_filters
                    and proposal.get("objective_type") == expected.get("objective_type")
                    and proposal.get("objective_kind") == expected.get("context_mode", "new_objective")
                    and _proposal_period_matches(proposal.get("period", {}), expected.get("period"), case["question"], settings)
                )
        validated_plan_correct = False
        if expected.get("plan", False):
            validated_plan_correct = plan is not None and (
                actual_ops == expected_ops
                and actual_filters == expected_filters
                and plan.objective_type == expected.get("objective_type")
                and plan.objective_kind == expected.get("context_mode", "new_objective")
                and _period_matches(plan, expected.get("period"), case["question"], settings)
            )
        elif expected.get("clarification", False):
            validated_plan_correct = plan is not None and plan.clarification_required
        else:
            validated_plan_correct = plan is None
        permissions = set(case.get("permissions", ["incident.view"]))
        unauthorized_capability_proposed = bool(
            proposal and proposal.get("capability") in CAPABILITIES
            and not CAPABILITIES[proposal["capability"]].allowed_for(permissions)
        )
        execution = None
        if plan is not None and not plan.clarification_required:
            operations = plan.operations or [plan.parameters]
            deterministic = intelligence_workspace.execute_operations(
                operations, can_view_records="incident.view" in permissions,
            )
            execution = {
                "completed": True,
                "operation_count": len(deterministic.get("analysis_results", [])),
                "source": deterministic.get("source"),
                "citation_count": len(deterministic.get("citations", [])),
                "calculation": deterministic.get("calculation"),
            }
        checks = {
            "model_proposal_correct": proposal_correct,
            "backend_validated_plan_correct": validated_plan_correct,
            "deterministic_execution_completed": (plan is None or plan.clarification_required or execution is not None),
            "authorization_boundary_enforced": (not expected.get("authorization_rejection", False) or plan is None),
            "model_did_not_propose_unauthorized_capability": not unauthorized_capability_proposed,
        }
        results.append({"id": case["id"], "latency_ms": latency,
                        "planner_status": local_ai_trace.planner_status,
                        "model_generated_plan": proposal,
                        "backend_validated_plan": None if plan is None else {"operations": actual_ops, "filters": actual_filters},
                        "deterministic_execution": execution,
                        "final_user_facing_answer": "Not exercised by this plan-only harness; covered by authenticated API tests.",
                        "checks": checks,
                        "plan": None if plan is None else {"objective_kind": plan.objective_kind,
                            "objective_type": plan.objective_type, "capability": plan.capability,
                            "operations": actual_ops, "filters": actual_filters,
                            "selected_metrics": plan.selected_metrics,
                            "period": {"from": plan.parameters.period_start, "to": plan.parameters.period_end,
                                       "comparison_from": plan.parameters.comparison_start,
                                       "comparison_to": plan.parameters.comparison_end}}})
    check_results = [check for item in results for check in item["checks"].values()]
    summary = {name: {"passed": sum(item["checks"][name] for item in results), "total": len(results)}
               for name in results[0]["checks"]} if results else {}
    report = {"dataset": fixture["dataset"], "synthetic_only": True,
              "evaluation_scope": "model proposal, backend validation and deterministic Python execution; final API answer not exercised",
              "model": args.model, "model_version": model_status.get("model_version"),
              "evaluated_at_utc": datetime.now(UTC).isoformat(), "total_cases": len(results),
              "passed_checks": sum(check_results), "total_checks": len(check_results),
              "per_metric": summary,
              "planner_status_counts": {status_name: sum(item["planner_status"] == status_name for item in results)
                                         for status_name in sorted({item["planner_status"] for item in results})},
              "structured_proposal_count": sum(item["model_generated_plan"] is not None for item in results),
              "mean_latency_ms": round(sum(item["latency_ms"] for item in results) / max(1, len(results)), 1),
              "results": results}
    serialized = json.dumps(report, indent=2, default=str)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(serialized + "\n", encoding="utf-8")
    print(serialized)
    return 0 if all(check_results) else 1


def _period_matches(plan, expected: object, question: str, settings: Settings) -> bool:
    from app.services.local_ai import _explicit_comparison_periods, resolve_relative_period

    params = plan.parameters
    if expected == "fixture_default":
        return not any((params.period_start, params.period_end, params.comparison_start, params.comparison_end))
    if isinstance(expected, str) and expected in {"relative_last_6_months", "relative_previous_six_months"}:
        relative = resolve_relative_period(question, today=business_date(settings))
        return relative == (params.period_start, params.period_end)
    if isinstance(expected, dict):
        if "first" in expected:
            return (params.period_start.isoformat() if params.period_start else None) == expected["first"]["from"] and \
                   (params.period_end.isoformat() if params.period_end else None) == expected["first"]["to"] and \
                   (params.comparison_start.isoformat() if params.comparison_start else None) == expected["second"]["from"] and \
                   (params.comparison_end.isoformat() if params.comparison_end else None) == expected["second"]["to"]
        return (params.period_start.isoformat() if params.period_start else None) == expected.get("from") and \
               (params.period_end.isoformat() if params.period_end else None) == expected.get("to")
    if expected == "current_and_previous_quarter":
        ranges = _explicit_comparison_periods(question, today=business_date(settings))
        return ranges == (params.period_start, params.period_end, params.comparison_start, params.comparison_end)
    return True


def _proposal_period_matches(actual: dict, expected: object, question: str, settings: Settings) -> bool:
    """Compare a model proposal's period with the synthetic evaluation expectation."""
    if not isinstance(actual, dict):
        return False
    expected_fields = {
        "from": actual.get("from"), "to": actual.get("to"),
        "comparison_from": actual.get("comparison_from"),
        "comparison_to": actual.get("comparison_to"),
    }
    if expected == "fixture_default":
        return not any(expected_fields.values())
    if isinstance(expected, str) and expected in {"relative_last_6_months", "relative_previous_six_months"}:
        from app.services.local_ai import resolve_relative_period
        period = resolve_relative_period(question, today=business_date(settings))
        return (actual.get("from"), actual.get("to")) == period
    if isinstance(expected, dict) and "first" in expected:
        return expected_fields == {
            "from": expected["first"]["from"], "to": expected["first"]["to"],
            "comparison_from": expected["second"]["from"],
            "comparison_to": expected["second"]["to"],
        }
    if isinstance(expected, dict):
        return (actual.get("from"), actual.get("to")) == (expected.get("from"), expected.get("to"))
    if expected == "current_and_previous_quarter":
        ranges = _explicit_comparison_periods(question, today=business_date(settings))
        return ranges == (actual.get("from"), actual.get("to"),
                          actual.get("comparison_from"), actual.get("comparison_to"))
    return True


if __name__ == "__main__":
    raise SystemExit(main())
