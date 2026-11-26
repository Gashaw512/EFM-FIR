"""Deterministic analytics over the fixed synthetic EFM demonstration fixture."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

from app.services.intelligence_demo import EFM_SYNTHETIC_RECORDS, _money


def _group(rows: list[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    counts = Counter(row[key] for row in rows)
    return [{"label": label, "count": count} for label, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))]


def analytics(*, start: date | None = None, end: date | None = None, category: str | None = None,
              region: str | None = None, department: str | None = None, can_view_records: bool = True) -> dict[str, Any]:
    rows = [row for row in EFM_SYNTHETIC_RECORDS if row["confirmed"]]
    if start:
        rows = [row for row in rows if row["date"] >= start]
    if end:
        rows = [row for row in rows if row["date"] <= end]
    for field, value in (("category", category), ("region", region), ("department", department)):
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


def answer_question(question: str, *, can_view_records: bool = True) -> dict[str, Any]:
    """Interpret common question intents with deterministic analytics, never generated SQL."""
    text = " ".join(question.split())
    if not text or len(text) > 500:
        raise ValueError("Enter a question of 1 to 500 characters.")
    today = date.today()
    lower = text.casefold()
    if "coordination" in lower and ("request" in lower or "outstanding" in lower or "department" in lower):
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
    start = None
    if "last six months" in lower or "past six months" in lower:
        start = today - timedelta(days=183)
    elif "this quarter" in lower or "current quarter" in lower:
        quarter_month = ((today.month - 1) // 3) * 3 + 1
        start = date(today.year, quarter_month, 1)
    data = analytics(start=start, end=today, can_view_records=can_view_records)
    if "region" in lower or "regional" in lower:
        focus, rows = "regional distribution", data["by_region"]
    elif "department" in lower or "outstanding" in lower or "coordination" in lower:
        focus, rows = "departmental incident distribution", data["by_department"]
    elif "method" in lower or "scheme" in lower or "pattern" in lower or "similar" in lower:
        focus, rows = "recorded method distribution", data["by_method"]
    elif "categor" in lower or "type" in lower:
        focus, rows = "fraud category distribution", data["by_category"]
    elif "quarter" in lower and ("compar" in lower or "previous" in lower):
        now = date.today()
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
    elif "loss" in lower or "financial" in lower or "exposure" in lower:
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
