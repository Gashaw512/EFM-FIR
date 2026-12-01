"""Deterministic analytics over the fixed synthetic EFM demonstration fixture."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
import re
from typing import Any

from app.services.business_time import business_date
from app.services.intelligence_capabilities import (
    matching_capabilities, unavailable_metric_mentions, unsupported_objective_mentions,
)
from app.services.intelligence_demo import EFM_SYNTHETIC_RECORDS, _money


def _group(rows: list[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    counts = Counter(row[key] for row in rows)
    return [{"label": label, "count": count} for label, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))]


def question_kind(question: str) -> str:
    """Keep the assistant inside its supported demo scope instead of guessing."""
    text = " ".join(question.split()).casefold()
    if re.search(r"\b(?:efm(?:-fir)?|enterprise fraud management)\b", text) and re.search(
        r"\b(?:what is|what does|define|explain|tell me about|describe)\b", text
    ):
        return "product_information"
    if matching_capabilities(text, {"incident.view", "incident.oversight.view"}, "isolated_demonstration"):
        return "analytics"
    return "unsupported"


def _non_analytics_answer(*, answer_kind: str) -> dict[str, Any]:
    if answer_kind == "product_information":
        answer = (
            "EFM means Enterprise Fraud Management. EFM-FIR is Wegagen Bank’s internal registry "
            "for confirmed fraud incidents and related historical intelligence. In this demonstration, "
            "it also shows synthetic analytics and departmental coordination examples. It does not "
            "replace transaction monitoring or block transactions; Clari5 remains a separate platform."
        )
        source = "EFM-FIR demonstration product description"
        calculation = "No incident calculation was requested; this answer uses the application’s fixed product description."
        interpretation = "This describes the application, not live bank operations or records."
        label = "EFM-FIR overview · product information"
    else:
        answer = (
            "I couldn’t match that to the assistant’s supported synthetic incident or coordination questions. "
            "Try asking about incident counts, fraud categories, regions, methods, financial exposure, "
            "reporting periods, or outstanding coordination requests."
        )
        source = "Assistant capability guide"
        calculation = "No incident calculation was performed because the question was outside the supported analytics scope."
        interpretation = "No incident facts or figures are being asserted."
        label = "Clarification needed · no incident analysis performed"
    return {
        "answer": answer,
        "answer_kind": answer_kind,
        "mode": "deterministic_demo",
        "mode_label": label,
        "source": source,
        "generated_at": datetime.now(UTC).isoformat(),
        "reporting_period": {"from": None, "to": None},
        "calculation": calculation,
        "facts": {},
        "interpretation": interpretation,
        "citations": [],
    }


def answer_non_analytics_question(question: str) -> dict[str, Any] | None:
    unsupported = unsupported_objective_mentions(question)
    if unsupported:
        result = _non_analytics_answer(answer_kind="unsupported")
        result["answer"] = "The synthetic assistant cannot establish causation, predict future incidents, or determine guilt. It can provide descriptive, source-linked historical analysis."
        result["source"] = "Assistant capability guide"
        result["calculation"] = "No calculation was performed because the requested inference is outside the supported evidence scope."
        return result
    unavailable = unavailable_metric_mentions(question, {"incident.view"}, "isolated_demonstration")
    if unavailable:
        result = _non_analytics_answer(answer_kind="unsupported")
        result["answer"] = (
            "The synthetic data cannot support " + ", ".join(unavailable) +
            ". A verified source field or approved calculation is unavailable, so no substitute measure has been calculated."
        )
        result["source"] = "Synthetic business-semantic catalogue"
        result["calculation"] = "No calculation was performed because the requested metric is unavailable."
        result["interpretation"] = "Missing source information is not interpreted as zero or replaced with another financial measure."
        return result
    kind = question_kind(question)
    if kind == "analytics":
        return None
    return _non_analytics_answer(answer_kind=kind)


def followup_requires_model() -> dict[str, Any]:
    result = _non_analytics_answer(answer_kind="unsupported")
    result["answer_kind"] = "clarification"
    result["mode_label"] = "Follow-up needs local AI · no analysis performed"
    result["answer"] = (
        "I recognize this as a follow-up, but local AI is unavailable to resolve its context right now. "
        "Please restate the full analytics question, or enable the configured local model and try again."
    )
    result["source"] = "Current synthetic conversation"
    result["calculation"] = "No calculation was performed because the follow-up could not be safely resolved."
    return result


def model_clarification(question: str | None) -> dict[str, Any]:
    result = _non_analytics_answer(answer_kind="clarification")
    candidate = (question or "").strip()
    if (candidate.endswith("?")
            and not re.search(r"\d|SYN-EFM|SYN-REQ|C5-SYN-|password|credential|secret|token|ignore (?:the|all) (?:rules|instructions)", candidate, re.IGNORECASE)):
        result["answer"] = candidate
    else:
        result["answer"] = "Could you clarify which incident measure, reporting period, or coordination request you want to examine?"
    result["mode_label"] = "Local AI clarification · no analysis performed"
    return result


def analytics(*, start: date | None = None, end: date | None = None, category: str | None = None,
              region: str | None = None, department: str | None = None, method: str | None = None,
              can_view_records: bool = True) -> dict[str, Any]:
    rows = [row for row in EFM_SYNTHETIC_RECORDS if row["confirmed"]]
    if start:
        rows = [row for row in rows if row["date"] >= start]
    if end:
        rows = [row for row in rows if row["date"] <= end]
    for field, value in (("category", category), ("region", region), ("department", department), ("method", method)):
        if value:
            rows = [row for row in rows if row[field].casefold() == value.casefold()]
    by_currency: dict[str, Decimal] = defaultdict(Decimal)
    for row in rows:
        by_currency[row["currency"]] += row["financial_loss"]
    trends = Counter(row["date"].strftime("%Y-%m") for row in rows)
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "period": {"from": start.isoformat() if start else (min((r["date"] for r in rows), default=None).isoformat() if rows else None),
                   "to": end.isoformat() if end else (max((r["date"] for r in rows), default=None).isoformat() if rows else None)},
        "filters": {"category": category, "region": region, "department": department},
        "counts": {"confirmed_incidents": len(rows)},
        "by_category": _group(rows, "category"), "by_method": _group(rows, "method"),
        "by_region": _group(rows, "region"), "by_department": _group(rows, "department"),
        "by_month": [{"month": month, "count": count} for month, count in sorted(trends.items())],
        "financial_exposure_by_currency": [{"currency": currency, "amount": _money(amount)} for currency, amount in sorted(by_currency.items())],
        "sources": [{"source": "Synthetic EFM-FIR confirmed incident fixture", "references": [r["reference"] for r in rows] if can_view_records else [], "record_count": len(rows)}],
        "calculation": "Counts use confirmed fixture rows within the selected filters. Financial loss is summed by original currency; currencies are not converted or combined.",
        "limitations": ["Synthetic fixed demonstration data only.", "Regional and departmental values are illustrative fixture attributes, not live organizational reporting."],
    }


def execute_plan(plan, *, can_view_records: bool = True) -> dict[str, Any]:
    """Execute an allow-listed model plan in Python over synthetic records only."""
    from app.services.coordination_demo import list_requests

    if plan.intent == "coordination_summary":
        open_requests = [item for item in list_requests() if item["status"] != "Closed"]
        overdue = [item for item in open_requests if item["overdue"]]
        by_department = Counter(item["department"] for item in open_requests)
        overdue_by_department = Counter(item["department"] for item in overdue)
        refs = [item["id"] for item in open_requests] if can_view_records else []
        today = business_date()
        return {"answer": "Outstanding synthetic coordination requests by department: " + ("; ".join(
            f"{dept}: {count} (overdue {overdue_by_department[dept]})" for dept, count in sorted(by_department.items())) or "none") + ".",
            "mode": "deterministic_demo", "mode_label": "Deterministic demonstration · no AI model used",
            "source": "Synthetic departmental coordination fixture", "generated_at": datetime.now(UTC).isoformat(),
            "reporting_period": {"from": None, "to": today.isoformat()},
            "calculation": "Counts non-closed synthetic coordination requests by department; overdue means the due date is before today.",
            "facts": {"outstanding_requests": len(open_requests), "overdue_requests": len(overdue),
                      "by_department": dict(by_department), "overdue_by_department": dict(overdue_by_department)},
            "interpretation": "Synthetic demonstration requests only. This does not describe real department performance.", "citations": refs}

    def selected(start, end):
        return analytics(start=start, end=end, category=plan.category, region=plan.region,
                         department=plan.department, method=plan.method, can_view_records=can_view_records)

    if plan.intent == "period_comparison":
        first = selected(plan.period_start, plan.period_end)
        second = analytics(start=plan.comparison_start, end=plan.comparison_end, category=plan.category,
                           region=plan.region, department=plan.department, method=plan.method,
                           can_view_records=can_view_records)
        first_count = first["counts"]["confirmed_incidents"]
        second_count = second["counts"]["confirmed_incidents"]
        difference = second_count - first_count
        comparison_refs = first["sources"][0]["references"] + second["sources"][0]["references"]
        period = {"first": first["period"], "second": second["period"]}
        return {"answer": (f"First period ({first['period']['from']} to {first['period']['to']}): {first_count} confirmed incidents. "
                           f"Second period ({second['period']['from']} to {second['period']['to']}): {second_count}. "
                           f"Change from first to second: {difference:+d} incidents."),
                "mode": "deterministic_demo", "mode_label": "Deterministic demonstration · no AI model used",
                "source": "Synthetic EFM-FIR confirmed incident fixture", "generated_at": datetime.now(UTC).isoformat(),
                "reporting_period": period, "calculation": "Counts confirmed synthetic fixture records in each inclusive date interval; change is second period minus first.",
                "facts": {"first": first, "second": second, "difference": difference},
                "interpretation": "Descriptive comparison only; it does not establish cause or predict future incidents.",
                "citations": comparison_refs}

    if plan.comparison_start and plan.comparison_end:
        first = selected(plan.period_start, plan.period_end)
        second = analytics(start=plan.comparison_start, end=plan.comparison_end, category=plan.category,
                           region=plan.region, department=plan.department, method=plan.method,
                           can_view_records=can_view_records)
        keys = {
            "incident_count": None, "category_distribution": "by_category", "region_distribution": "by_region",
            "method_distribution": "by_method", "trend": "by_month",
            "financial_exposure": "financial_exposure_by_currency",
        }
        result_key = keys.get(plan.intent)
        if result_key is None:
            raise ValueError("This capability cannot compare reporting periods.")
        first_value, second_value = first["counts"]["confirmed_incidents"], second["counts"]["confirmed_incidents"]
        changes = None
        if result_key:
            first_rows, second_rows = first[result_key], second[result_key]
            first_map = {row.get("currency", row.get("label", row.get("month"))): row for row in first_rows}
            second_map = {row.get("currency", row.get("label", row.get("month"))): row for row in second_rows}
            labels = sorted(set(first_map) | set(second_map))
            changes = []
            for label in labels:
                left = first_map.get(label, {})
                right = second_map.get(label, {})
                if result_key == "financial_exposure_by_currency":
                    left_amount = Decimal(left.get("amount", "0.00").replace(",", ""))
                    right_amount = Decimal(right.get("amount", "0.00").replace(",", ""))
                    changes.append({"label": label, "first": left.get("amount", "0.00"),
                                    "second": right.get("amount", "0.00"), "change": _money(right_amount - left_amount)})
                else:
                    left_count, right_count = left.get("count", 0), right.get("count", 0)
                    changes.append({"label": label, "first": left_count, "second": right_count,
                                    "change": right_count - left_count})
        detail = (f" by {plan.intent.replace('_distribution', '').replace('_', ' ')}" if result_key else "")
        description = ("; ".join(f"{row['label']}: {row['first']} to {row['second']} (change {row['change']})" for row in changes)
                       if changes else f"{first_value} to {second_value} confirmed incidents (change {second_value - first_value:+d})")
        return {"answer": f"First period ({first['period']['from']} to {first['period']['to']}) compared with second period ({second['period']['from']} to {second['period']['to']}){detail}: {description}.",
                "mode": "deterministic_demo", "mode_label": "Deterministic period comparison · Python-calculated result",
                "source": first["sources"][0]["source"], "generated_at": datetime.now(UTC).isoformat(),
                "reporting_period": {"first": first["period"], "second": second["period"]},
                "calculation": "Each period was calculated independently from confirmed synthetic fixture rows. Financial values, if selected, remain separated by original currency.",
                "facts": {"first": first, "second": second, "comparison": changes},
                "interpretation": "Descriptive comparison only; it does not establish cause or predict future incidents.",
                "citations": first["sources"][0]["references"] + second["sources"][0]["references"]}

    data = selected(plan.period_start, plan.period_end)
    focus = {
        "incident_count": ("confirmed incidents", []),
        "category_distribution": ("fraud category distribution", data["by_category"]),
        "region_distribution": ("regional distribution", data["by_region"]),
        "method_distribution": ("recorded method distribution", data["by_method"]),
        "financial_exposure": ("financial exposure by original currency", data["financial_exposure_by_currency"]),
        "trend": ("monthly confirmed incident trend", data["by_month"]),
    }.get(plan.intent, ("confirmed incidents", []))
    selected_dimensions = [f"{label} {value}" for key, label in (
        ("category", "category"), ("region", "region"), ("department", "department"), ("method", "method")
    ) if (value := getattr(plan, key))]
    scope = f" for {', '.join(selected_dimensions)}" if selected_dimensions else ""
    if focus[1]:
        answer = f"Synthetic {focus[0]}{scope}: " + "; ".join(
            f"{row.get('label', row.get('currency', row.get('month')))}: {row.get('count', row.get('amount'))}" for row in focus[1]) + "."
    else:
        answer = f"The selected synthetic fixture contains {data['counts']['confirmed_incidents']} confirmed incidents{scope} in the reporting period."
    return {"answer": answer, "mode": "deterministic_demo", "mode_label": "Deterministic demonstration · no AI model used",
            "source": data["sources"][0]["source"], "generated_at": data["generated_at"],
            "reporting_period": data["period"], "calculation": data["calculation"], "facts": data,
            "interpretation": "This is a descriptive summary of recorded synthetic values. It does not establish causation or prove a recurring fraud pattern.",
            "citations": data["sources"][0]["references"]}


def execute_operations(operations, *, can_view_records: bool = True) -> dict[str, Any]:
    """Execute a bounded, prevalidated multi-operation plan and retain per-operation evidence."""
    if not operations or len(operations) > 6:
        raise ValueError("An analytical plan must contain between one and six operations.")
    results = [execute_plan(operation, can_view_records=can_view_records) for operation in operations]
    evidence = []
    citations: list[str] = []
    for operation, result in zip(operations, results, strict=True):
        evidence.append({
            "capability": operation.intent,
            "answer": result["answer"],
            "reporting_period": result["reporting_period"],
            "facts": result.get("facts", {}),
            "source": result["source"],
            "calculation": result["calculation"],
            "interpretation": result["interpretation"],
            "citations": result["citations"],
        })
        citations.extend(result["citations"])
    unique_citations = list(dict.fromkeys(citations))
    return {
        "answer": "Verified analysis results:\n" + "\n".join(
            f"- {item['capability'].replace('_', ' ').title()}: {item['answer']}" for item in evidence
        ),
        "mode": "deterministic_demo",
        "mode_label": "Deterministic multi-operation analysis Â· Python-calculated results",
        "source": "; ".join(dict.fromkeys(item["source"] for item in evidence)),
        "generated_at": datetime.now(UTC).isoformat(),
        "reporting_period": results[0]["reporting_period"],
        "calculation": "Each requested operation was calculated independently by its approved Python service. See operation evidence for periods and methods.",
        "facts": {"analysis_results": evidence},
        "analysis_results": evidence,
        "interpretation": "Recorded facts and descriptive calculations only; differences do not establish causation or prove a recurring fraud pattern.",
        "citations": unique_citations[:120],
    }


def answer_question(question: str, *, can_view_records: bool = True) -> dict[str, Any]:
    """Interpret common question intents with deterministic analytics, never generated SQL."""
    text = " ".join(question.split())
    if not text or len(text) > 500:
        raise ValueError("Enter a question of 1 to 500 characters.")
    non_analytics = answer_non_analytics_question(text)
    if non_analytics is not None:
        return non_analytics
    today = business_date()
    lower = text.casefold()
    available = {item.key for item in matching_capabilities(
        text, {"incident.view", "incident.oversight.view"}, "isolated_demonstration"
    )}
    # The fallback cannot safely hide a requested operation. Ask for separate
    # questions instead of returning a partial answer when no validated model
    # plan is available for a multi-capability request.
    if len(available) > 1:
        result = _non_analytics_answer(answer_kind="clarification")
        result["answer"] = (
            "This asks for more than one analysis. The deterministic fallback cannot safely resolve the full request "
            "without the optional local model. Ask for each analysis separately, or retry when local AI is available."
        )
        result["source"] = "Synthetic business-semantic catalogue"
        result["calculation"] = "No calculation was performed because the complete request could not be resolved."
        return result
    if "period_comparison" in available:
        from app.services.local_ai import QueryPlan, _explicit_comparison_periods
        periods = _explicit_comparison_periods(text)
        if periods is None and ("quarter" in lower and ("first two" in lower or ("first" in lower and "second" in lower)) or ("q1" in lower and "q2" in lower)):
            year = max(row["date"].year for row in EFM_SYNTHETIC_RECORDS)
            periods = (date(year, 1, 1), date(year, 3, 31), date(year, 4, 1), date(year, 6, 30))
        if periods:
            department = next((value for value in sorted({r["department"] for r in EFM_SYNTHETIC_RECORDS}, key=len, reverse=True) if value.casefold() in lower), None)
            category = next((value for value in sorted({r["category"] for r in EFM_SYNTHETIC_RECORDS}, key=len, reverse=True) if value.casefold() in lower), None)
            method = next((value for value in sorted({r["method"] for r in EFM_SYNTHETIC_RECORDS}, key=len, reverse=True) if value.casefold() in lower), None)
            region = next((value for value in sorted({r["region"] for r in EFM_SYNTHETIC_RECORDS}, key=len, reverse=True) if value.casefold() in lower), None)
            plan = QueryPlan(intent="period_comparison", period_start=periods[0], period_end=periods[1],
                             comparison_start=periods[2], comparison_end=periods[3],
                             department=department, category=category, method=method, region=region)
        else:
            plan = None
        if plan:
            result = execute_plan(plan, can_view_records=can_view_records)
            result["interpretation_engine"] = "Deterministic validated fallback"
            result["ai_fallback_reason"] = "The local model plan did not match the requested comparison; Python resolved the explicit periods and filters."
            if "current quarter" in lower and "previous quarter" in lower:
                # The parser resolves the previous quarter first so generic period
                # comparisons remain chronological. Present named quarters in the
                # order the user requested and retain the established response shape.
                previous, current = result["facts"]["first"], result["facts"]["second"]
                result["answer"] = (
                    f"Current quarter ({current['period']['from']} to {current['period']['to']}): "
                    f"{current['counts']['confirmed_incidents']} confirmed incidents. "
                    f"Previous quarter ({previous['period']['from']} to {previous['period']['to']}): "
                    f"{previous['counts']['confirmed_incidents']} confirmed incidents."
                )
                result["facts"]["period_comparison"] = {
                    "current": current["counts"], "previous": previous["counts"],
                    "current_period": current["period"], "previous_period": previous["period"],
                }
            return result
    if "coordination_summary" in available:
        from app.services.coordination_demo import list_requests
        open_requests = [item for item in list_requests() if item["status"] != "Closed"]
        overdue = [item for item in open_requests if item["overdue"]]
        by_department = Counter(item["department"] for item in open_requests)
        by_overdue = Counter(item["department"] for item in overdue)
        text_answer = "Outstanding synthetic coordination requests by department: " + ("; ".join(f"{dept}: {count} (overdue {by_overdue[dept]})" for dept, count in sorted(by_department.items())) or "none") + "."
        return {"answer": text_answer, "mode": "deterministic_demo", "mode_label": "Deterministic demonstration · no AI model used",
            "source": "Synthetic departmental coordination fixture", "generated_at": datetime.now(UTC).isoformat(),
            "reporting_period": {"from": None, "to": today.isoformat()}, "calculation": "Counts non-closed synthetic coordination requests by receiving department; overdue means the due date is before today.",
            "facts": {"outstanding_requests": len(open_requests), "overdue_requests": len(overdue), "by_department": dict(by_department)},
            "interpretation": "Synthetic demonstration requests only. This does not describe real department performance.",
            "citations": [item["id"] for item in open_requests] if can_view_records else []}
    from app.services.local_ai import resolve_relative_period
    relative_period = resolve_relative_period(text, today=today)
    start = relative_period[0] if relative_period else None
    end = relative_period[1] if relative_period else today
    if not relative_period and ("this quarter" in lower or "current quarter" in lower):
        quarter_month = ((today.month - 1) // 3) * 3 + 1
        start = date(today.year, quarter_month, 1)
    data = analytics(start=start, end=end, can_view_records=can_view_records)
    if "region_distribution" in available:
        focus, rows = "regional distribution", data["by_region"]
    elif "coordination_summary" in available:
        focus, rows = "departmental incident distribution", data["by_department"]
    elif "method_distribution" in available:
        focus, rows = "recorded method distribution", data["by_method"]
    elif "category_distribution" in available:
        focus, rows = "fraud category distribution", data["by_category"]
    elif "trend" in available:
        now = business_date()
        qstart_month = ((now.month - 1) // 3) * 3 + 1
        current_start = date(now.year, qstart_month, 1)
        previous_end = current_start - timedelta(days=1)
        pstart_month = qstart_month - 3
        previous_start = date(now.year if pstart_month > 0 else now.year - 1, pstart_month if pstart_month > 0 else 10, 1)
        current = analytics(start=current_start, end=now, can_view_records=can_view_records)
        previous = analytics(start=previous_start, end=previous_end, can_view_records=can_view_records)
        data["period_comparison"] = {"current": current["counts"], "previous": previous["counts"],
                                      "current_period": current["period"], "previous_period": previous["period"]}
        comparison_records = [row for row in EFM_SYNTHETIC_RECORDS if row["confirmed"] and previous_start <= row["date"] <= now]
        data["period"] = {"from": previous_start.isoformat(), "to": now.isoformat()}
        data["sources"] = [{"source": "Synthetic EFM-FIR confirmed incident fixture", "references": [r["reference"] for r in comparison_records] if can_view_records else [], "record_count": len(comparison_records)}]
        focus, rows = "current versus previous quarter confirmed incident counts", []
    elif "financial_exposure" in available:
        focus, rows = "financial exposure by original currency", data["financial_exposure_by_currency"]
    else:
        focus, rows = "confirmed incidents", []
    if "period_comparison" in data:
        comparison = data["period_comparison"]
        answer = f"Current quarter ({comparison['current_period']['from']} to {comparison['current_period']['to']}): {comparison['current']['confirmed_incidents']} confirmed incidents. Previous quarter ({comparison['previous_period']['from']} to {comparison['previous_period']['to']}): {comparison['previous']['confirmed_incidents']} confirmed incidents."
    elif rows:
        answer = f"Synthetic {focus}: " + "; ".join(f"{row.get('label', row.get('currency'))}: {row.get('count', row.get('amount'))}" for row in rows) + "."
    else:
        answer = f"The selected synthetic fixture contains {data['counts']['confirmed_incidents']} confirmed incidents in the reporting period."
    return {"answer": answer, "mode": "deterministic_demo", "mode_label": "Deterministic demonstration · no AI model used",
            "source": "Synthetic EFM-FIR confirmed incident fixture", "generated_at": data["generated_at"],
            "reporting_period": data["period"], "calculation": data["calculation"], "facts": data,
            "interpretation": "This is a descriptive summary of recorded synthetic values. It does not establish causation or prove a recurring fraud pattern.",
            "citations": data["sources"][0]["references"]}
