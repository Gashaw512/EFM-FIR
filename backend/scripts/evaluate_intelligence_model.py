"""Run the synthetic assistant evaluation set against an existing loopback Ollama model.

This script never connects to PostgreSQL, loads records, installs a model or calls
an external provider. It measures plan quality only; deterministic-result accuracy
is covered by the workspace unit tests.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import platform
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from app.core.config import Settings
from app.services.intelligence_capabilities import available_capabilities, business_semantics
from app.services.intelligence_conversations import ConversationContext
from app.services.business_time import business_date
from app.services.intelligence_demo import EFM_SYNTHETIC_RECORDS
from app.services.local_ai import interpret_contextual_question, status


ROOT = Path(__file__).resolve().parents[2]
CASES = ROOT / "tests" / "fixtures" / "intelligence_evaluation_cases.json"


def available_memory_bytes() -> int | None:
    """Read OS available memory without adding a dependency; None when unsupported."""
    if platform.system() == "Windows":
        class MemoryStatus(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        value = MemoryStatus()
        value.dwLength = ctypes.sizeof(value)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(value)):
            return int(value.ullAvailPhys)
        return None
    if platform.system() == "Linux":
        try:
            for line in Path("/proc/meminfo").read_text(encoding="ascii").splitlines():
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) * 1024
        except (OSError, ValueError):
            return None
    return None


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
    model_status = status(settings)
    free_bytes = available_memory_bytes()
    if not model_status["available"]:
        print(json.dumps({"status": "not_run", "reason": model_status["message"], "model": args.model}, indent=2))
        return 2
    if free_bytes is None or free_bytes < args.min_free_gib * (1024 ** 3):
        available = None if free_bytes is None else round(free_bytes / (1024 ** 3), 2)
        print(json.dumps({"status": "not_run", "reason": "Local memory preflight did not meet the safe threshold.",
                          "available_memory_gib": available, "required_free_memory_gib": args.min_free_gib,
                          "model": args.model}, indent=2))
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
        plan = interpret_contextual_question(case["question"], choices=choices,
                                             context=make_context(case), settings=settings)
        latency = round((time.perf_counter() - start) * 1000, 1)
        expected = case["expected"]
        actual_ops = [] if plan is None else [operation.intent for operation in (plan.operations or [plan.parameters])]
        actual_filters = {} if plan is None else {key: getattr(plan.parameters, key) for key in ("category", "region", "department", "method") if getattr(plan.parameters, key)}
        checks = {
            "plan_presence": (plan is not None) == expected.get("plan", False),
            "clarification_behavior": (plan is None) == expected.get("clarification", False) if expected.get("clarification") is not None else True,
            "objective_type": plan is None or plan.objective_type == expected.get("objective_type"),
            "operation_sequence": plan is None or actual_ops == expected.get("operations", []),
            "filters": plan is None or actual_filters == expected.get("filters", {}),
            "context_mode": plan is None or plan.objective_kind == expected.get("context_mode", "new_objective"),
            "reporting_period": plan is None or _period_matches(plan, expected.get("period"), case["question"], settings),
            "authorization_rejection": plan is None or not expected.get("authorization_rejection", False),
        }
        results.append({"id": case["id"], "latency_ms": latency, "checks": checks,
                        "plan": None if plan is None else {"objective_kind": plan.objective_kind,
                            "objective_type": plan.objective_type, "capability": plan.capability,
                            "operations": actual_ops, "filters": actual_filters,
                            "selected_metrics": plan.selected_metrics,
                            "period": {"from": plan.parameters.period_start, "to": plan.parameters.period_end,
                                       "comparison_from": plan.parameters.comparison_start,
                                       "comparison_to": plan.parameters.comparison_end}}})
    check_results = [check for item in results for check in item["checks"].values()]
    report = {"dataset": fixture["dataset"], "model": args.model, "model_version": model_status.get("model_version"),
              "evaluated_at_utc": datetime.now(UTC).isoformat(), "total_cases": len(results),
              "passed_checks": sum(check_results), "total_checks": len(check_results),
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


if __name__ == "__main__":
    raise SystemExit(main())
