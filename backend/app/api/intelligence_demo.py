"""Administrator-neutral synthetic demonstration endpoints using existing permissions only."""
from datetime import date
from io import BytesIO
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response
from openpyxl import Workbook
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, require_permission
from app.core.permissions import SYSTEM_HEALTH_MANAGE
from app.core.config import get_settings
from app.db.session import get_db
from app.services.audit import record_audit
from app.services import coordination_demo, intelligence_workspace, intelligence_conversations, local_ai
from app.services.intelligence_orchestrator import ConversationUnavailable, answer_question as orchestrate_question
from app.services.intelligence_demo_config import get_demo_config
from app.services.intelligence_demo import compare_synthetic_sources, import_clari5_synthetic_report
from app.services.intelligence_capabilities import business_semantics, capability_metadata
from app.services.intelligence_runtime import public_policy, runtime_policy
from app.services.ai_runtime_control import read_requested, write_requested
from app.schemas.intelligence import IntelligenceResponse

router = APIRouter(prefix="/intelligence-demo", tags=["intelligence-demo"])
_LOGGER = logging.getLogger(__name__)
INCIDENT_VIEW = "incident.view"
INCIDENT_OVERSIGHT = "incident.oversight.view"
REPORT_VIEW = "report.view"
REPORT_TYPES = {item["value"] for item in get_demo_config()["report_types"]}


def _require(ctx: AuthContext, *permissions: str) -> None:
    # These routes read/write only the fixed synthetic demonstration data. A
    # production or ordinary development deployment must not expose that fixture
    # as though it were operational EFM-FIR information.
    if not runtime_policy(get_settings()).enabled:
        raise HTTPException(status_code=404, detail="This synthetic intelligence workspace is not enabled in this deployment")
    if not ctx.permissions.intersection(permissions):
        raise HTTPException(status_code=403, detail="You do not have permission to perform this action")


class QuestionRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    conversation_id: UUID | None = None


class AiRuntimeRequest(BaseModel):
    requested_enabled: bool


@router.get("/admin-ai-status")
def get_admin_demo_ai_status(_: AuthContext = Depends(require_permission(SYSTEM_HEALTH_MANAGE))):
    """Return a minimal fictional-demo status, separate from operational AI health."""
    result = local_ai.status(get_settings())
    return {
        "workspace_enabled": runtime_policy(get_settings()).enabled,
        "requested_enabled": bool(result.get("requested_enabled")),
        "available": bool(result.get("available")),
        "effective_state": result.get("effective_state", "runtime_state_error"),
        "provider": result.get("provider"),
        "model": result.get("model"),
        "message": result.get("message", "Demonstration status is unavailable."),
        "last_successful_health_check": result.get("last_successful_health_check"),
    }


class CoordinationCreate(BaseModel):
    incident_reference: str = Field(pattern=r"^SYN-EFM-\d{3}$")
    department: str = Field(min_length=1, max_length=80)
    subject: str = Field(min_length=3, max_length=160)
    description: str = Field(min_length=5, max_length=2000)
    due_date: date
    priority: str = "Normal"


class CoordinationAction(BaseModel):
    response: str | None = Field(default=None, max_length=4000)
    note: str | None = Field(default=None, max_length=300)
    department: str | None = Field(default=None, max_length=80)


@router.post("/query", response_model=IntelligenceResponse, response_model_exclude_none=True)
def ask_synthetic_efm(request: QuestionRequest, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    _require(ctx, INCIDENT_VIEW, INCIDENT_OVERSIGHT)
    try:
        return orchestrate_question(question=request.question, conversation_id=request.conversation_id,
                                    user_id=str(ctx.user.id), permissions=ctx.permissions, db=db)
    except ConversationUnavailable as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from None
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None

@router.delete("/conversations/{conversation_id}", status_code=204)
def clear_synthetic_conversation(conversation_id: UUID, ctx: AuthContext = Depends(get_auth_context),
                                 db: Session = Depends(get_db)):
    _require(ctx, INCIDENT_VIEW, INCIDENT_OVERSIGHT)
    intelligence_conversations.conversations.clear(str(ctx.user.id), conversation_id)
    record_audit(db, user_id=ctx.user.id, action="SYNTHETIC_INTELLIGENCE_CONVERSATION_CLEARED",
                 record_type="intelligence_conversation", details="Ephemeral synthetic conversation cleared; conversation content and identifier were not retained.")
    db.commit()
    return Response(status_code=204)


@router.get("/ai-status")
def get_ai_status(ctx: AuthContext = Depends(get_auth_context)):
    _require(ctx, INCIDENT_VIEW, INCIDENT_OVERSIGHT, REPORT_VIEW)
    result = local_ai.status()
    config = get_demo_config()
    capabilities = capability_metadata(ctx.permissions, result["runtime"]["operating_profile"])
    suggested_questions = list(dict.fromkeys(
        question for capability in capabilities for question in capability["suggested_questions"]
    ))
    fixture_records = intelligence_workspace.EFM_SYNTHETIC_RECORDS
    semantic_choices = {
        "categories": sorted({row["category"] for row in fixture_records}),
        "regions": sorted({row["region"] for row in fixture_records}),
        "departments": sorted({row["department"] for row in fixture_records}),
        "methods": sorted({row["method"] for row in fixture_records}),
    }
    result["configuration"] = {"dataset": config["dataset"], "suggested_questions": suggested_questions,
                               "report_types": config["report_types"], "departments": config["departments"],
                               "priorities": config["priorities"], "coordination_statuses": config["coordination_statuses"],
                               "incident_references": sorted(row["reference"] for row in intelligence_workspace.EFM_SYNTHETIC_RECORDS),
                               "capabilities": capabilities,
                               "business_semantics": business_semantics(
                                   ctx.permissions, result["runtime"]["operating_profile"], choices=semantic_choices
                               )}
    return result


@router.put("/ai-runtime")
def update_ai_runtime(
    body: AiRuntimeRequest,
    ctx: AuthContext = Depends(require_permission(SYSTEM_HEALTH_MANAGE)),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    if not runtime_policy(settings).enabled:
        raise HTTPException(status_code=404, detail="AI runtime control is only available in the isolated synthetic demonstration profile.")
    previous, state_error = read_requested(settings)
    if state_error:
        raise HTTPException(status_code=503, detail="AI runtime state is unavailable. Contact the system administrator.")
    if body.requested_enabled:
        allowed, reason, message = local_ai.enable_preflight(settings)
        if not allowed:
            raise HTTPException(status_code=409, detail={"code": reason, "message": message})
    try:
        previous = write_requested(body.requested_enabled, settings)
    except OSError:
        raise HTTPException(status_code=503, detail="AI runtime setting could not be saved. Contact the system administrator.") from None
    record_audit(
        db, user_id=ctx.user.id, action="SYNTHETIC_AI_RUNTIME_CHANGED", record_type="intelligence_runtime",
        previous_value={"requested_enabled": previous}, new_value={"requested_enabled": body.requested_enabled},
        details="System Administrator changed the requested local AI state for the synthetic demonstration.",
    )
    try:
        db.commit()
    except Exception:
        db.rollback()
        try:
            write_requested(previous, settings)
        except OSError:
            _LOGGER.exception("Failed to restore synthetic AI runtime state after audit commit failure")
        raise HTTPException(status_code=503, detail="AI setting could not be audited and was not applied. Contact the System Administrator.") from None
    return local_ai.status(settings)


@router.get("/analytics")
def get_synthetic_analytics(start: date | None = None, end: date | None = None, category: str | None = None,
                            region: str | None = None, department: str | None = None,
                            ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    _require(ctx, INCIDENT_VIEW, INCIDENT_OVERSIGHT)
    if start and end and start > end:
        raise HTTPException(status_code=422, detail="Start date must be on or before end date.")
    result = intelligence_workspace.analytics(start=start, end=end, category=category, region=region,
        department=department, can_view_records=INCIDENT_VIEW in ctx.permissions)
    result["runtime"] = public_policy(runtime_policy())
    _audit_action(db, ctx, "SYNTHETIC_ANALYTICS_VIEWED", "analytics", "Synthetic analytical summary viewed; no source data retained in the audit event.")
    return result


@router.get("/reports")
def get_management_report(start: date | None = None, end: date | None = None, category: str | None = None,
                          region: str | None = None, department: str | None = None,
                          report_type: str = "executive_summary",
                          ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    _require(ctx, REPORT_VIEW)
    if report_type not in REPORT_TYPES:
        raise HTTPException(status_code=422, detail="Choose a supported management report type.")
    if start and end and start > end:
        raise HTTPException(status_code=422, detail="Start date must be on or before end date.")
    data = intelligence_workspace.analytics(start=start, end=end, category=category, region=region, department=department,
        can_view_records=INCIDENT_VIEW in ctx.permissions)
    data["runtime"] = public_policy(runtime_policy())
    data["executive_summary"] = (f"The selected synthetic reporting period contains {data['counts']['confirmed_incidents']} confirmed incidents. "
        "Category, regional and financial summaries below describe this fixed fixture. Recommendations require human review.")
    data["report_type"] = report_type
    if report_type == "coordination_performance":
        requests = [item for item in coordination_demo.list_requests()
                    if (department is None or item["department"].casefold() == department.casefold())
                    and (start is None or date.fromisoformat(item["due_date"]) >= start)
                    and (end is None or date.fromisoformat(item["due_date"]) <= end)]
        data["coordination_summary"] = {"request_count": len(requests), "overdue_count": sum(1 for item in requests if item["overdue"]),
            "by_status": {status: sum(1 for item in requests if item["status"] == status) for status in sorted({item["status"] for item in requests})}}
        data["sources"] = [{"source": "Synthetic departmental coordination requests (filtered by due date)",
            "references": [item["id"] for item in requests] if INCIDENT_VIEW in ctx.permissions else [], "record_count": len(requests)}]
        data["period"] = {"from": start.isoformat() if start else None, "to": end.isoformat() if end else None}
        data["executive_summary"] = (f"The synthetic coordination fixture contains {data['coordination_summary']['request_count']} requests, "
            f"of which {data['coordination_summary']['overdue_count']} are overdue. Request states are shown separately from incident status.")
    elif report_type == "incident_overview":
        data["executive_summary"] = f"Incident overview: {data['counts']['confirmed_incidents']} confirmed synthetic incidents are included in this period. Category and regional counts are listed below."
    elif report_type == "historical_trends":
        data["executive_summary"] = "Monthly confirmed-incident trends are derived from the fixed synthetic records. " + "; ".join(f"{row['month']}: {row['count']}" for row in data["by_month"]) + "."
    elif report_type == "financial_exposure":
        data["executive_summary"] = "Synthetic financial exposure by original currency: " + ("; ".join(f"{row['currency']} {row['amount']}" for row in data["financial_exposure_by_currency"]) or "unavailable for this period") + ". No currency conversion is performed."
    elif report_type == "emerging_patterns":
        methods = sorted(data["by_method"], key=lambda row: (-row["count"], row["label"]))
        data["executive_summary"] = ("Most frequent recorded methods in the synthetic fixture: " + "; ".join(f"{row['label']} ({row['count']})" for row in methods[:3]) +
            ". These descriptive repetitions are not proof of an emerging or causal fraud pattern.") if methods else "No matching synthetic method records are available for this period."
    elif report_type == "management_recommendations":
        data["executive_summary"] = "Human review is required before action. Consider validating concentrations, period coverage and source completeness against authorized records before management decisions."
    ai_evidence = ({"report_type": report_type, "verified_summary": data["executive_summary"],
        "period": data["period"], "coordination": data.get("coordination_summary"),
        "source_references": data["sources"][0]["references"]} if report_type == "coordination_performance" else
        {"report_type": report_type, "verified_summary": data["executive_summary"], "period": data["period"],
        "incident_count": data["counts"]["confirmed_incidents"], "category_counts": data["by_category"],
        "regional_counts": data["by_region"], "exposure_by_currency": data["financial_exposure_by_currency"],
        "source_references": data["sources"][0]["references"]})
    ai_summary = local_ai.summarize(f"Prepare a concise management explanation for the {report_type} report.", ai_evidence)
    if ai_summary:
        data["ai_summary"] = ai_summary
    data["recommendations"] = ["Review concentrations alongside operational context before drawing conclusions.",
        "Use original source records to validate management decisions."]
    _audit_action(db, ctx, "SYNTHETIC_MANAGEMENT_REPORT_GENERATED", "report-preview", "Synthetic report preview generated; filters and source content not retained.")
    return data


@router.get("/reports.xlsx")
def download_management_report(start: date | None = None, end: date | None = None, category: str | None = None,
                               region: str | None = None, department: str | None = None,
                               report_type: str = "executive_summary",
                               ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    _require(ctx, REPORT_VIEW)
    if report_type not in REPORT_TYPES:
        raise HTTPException(status_code=422, detail="Choose a supported management report type.")
    if start and end and start > end:
        raise HTTPException(status_code=422, detail="Start date must be on or before end date.")
    from io import BytesIO
    from openpyxl import Workbook
    data = intelligence_workspace.analytics(start=start, end=end, category=category, region=region, department=department,
        can_view_records=INCIDENT_VIEW in ctx.permissions)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Synthetic Summary"
    sheet.append(["DEMONSTRATION ENVIRONMENT — SYNTHETIC DATA ONLY"])
    sheet.append(["Operating profile", runtime_policy().operating_profile])
    sheet.append(["Report type", report_type.replace("_", " ").title()])
    if report_type == "coordination_performance":
        requests = [item for item in coordination_demo.list_requests()
                    if (department is None or item["department"].casefold() == department.casefold())
                    and (start is None or date.fromisoformat(item["due_date"]) >= start)
                    and (end is None or date.fromisoformat(item["due_date"]) <= end)]
        sheet.append(["Source", "Synthetic departmental coordination requests"])
        sheet.append(["Due date period", start.isoformat() if start else "All", end.isoformat() if end else "All"])
        sheet.append(["Request reference", "Incident reference", "Department", "Status", "Due date", "Overdue"])
        for item in requests:
            sheet.append([item["id"], item["incident_reference"], item["department"], item["status"], item["due_date"], item["overdue"]])
    else:
        sheet.append(["Source", "Synthetic EFM-FIR confirmed incident fixture"])
        sheet.append(["Reporting period", data["period"]["from"], data["period"]["to"]])
        sheet.append(["Confirmed incidents", data["counts"]["confirmed_incidents"]])
        sheet.append(["Currency", "Financial loss"])
        for item in data["financial_exposure_by_currency"]:
            sheet.append([item["currency"], item["amount"]])
    _audit_action(db, ctx, "SYNTHETIC_MANAGEMENT_REPORT_EXPORTED", "report-xlsx", "Synthetic report workbook exported; report contents not retained in the audit event.")
    stream = BytesIO()
    workbook.save(stream)
    workbook.close()
    return Response(content=stream.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=efm-intelligence-synthetic-report.xlsx"})


def _audit_action(db: Session, ctx: AuthContext, action: str, reference: str, detail: str):
    record_audit(db, user_id=ctx.user.id, action=action, record_type="intelligence_demo_request", record_ref=reference,
                 details=detail)
    db.commit()


@router.get("/coordination/requests")
def list_synthetic_requests(ctx: AuthContext = Depends(get_auth_context)):
    _require(ctx, INCIDENT_VIEW)
    return {"departments": coordination_demo.DEPARTMENTS, "requests": coordination_demo.list_requests(), "synthetic": True}


@router.post("/coordination/requests")
def create_synthetic_request(request: CoordinationCreate, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    _require(ctx, "incident.edit")
    try:
        item = coordination_demo.create(**request.model_dump(), created_by=str(ctx.user.id))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    _audit_action(db, ctx, "SYNTHETIC_COORDINATION_REQUEST_CREATED", item["id"], "Synthetic request metadata only; response content is not retained in audit.")
    return coordination_demo.public_request(item)


@router.post("/coordination/requests/{request_id}/{action}")
def act_on_synthetic_request(request_id: str, action: str, request: CoordinationAction,
                             ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    review_actions = {"review", "clarify", "close", "reopen", "reassign", "escalation-draft"}
    _require(ctx, "incident.review" if action in review_actions else "incident.edit")
    if action == "escalation-draft":
        try:
            draft = coordination_demo.escalation_draft(request_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from None
        _audit_action(db, ctx, "SYNTHETIC_ESCALATION_DRAFT_PREPARED", request_id, "Synthetic escalation draft prepared; draft body was not retained in audit.")
        return draft
    try:
        item = coordination_demo.transition(request_id, action, actor_id=str(ctx.user.id), response=request.response, note=request.note, department=request.department)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from None
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from None
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    _audit_action(db, ctx, "SYNTHETIC_COORDINATION_" + action.upper().replace("-", "_"), request_id,
                  "Synthetic coordination state changed; free-text response was not retained in audit.")
    return coordination_demo.public_request(item)


@router.post("/coordination/reset")
def reset_synthetic_requests(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    _require(ctx, "incident.review")
    coordination_demo.reset()
    _audit_action(db, ctx, "SYNTHETIC_COORDINATION_RESET", "demo-fixture", "Synthetic demonstration requests reset.")
    return {"requests": coordination_demo.list_requests(), "synthetic": True}


@router.post("/clari5-report")
async def import_synthetic_clari5_report(file: UploadFile = File(...), ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    _require(ctx, REPORT_VIEW)
    if not file.filename or len(file.filename) > 120:
        raise HTTPException(status_code=422, detail="Provide a valid CSV or XLSX filename.")
    content = await file.read(1_000_001)
    await file.close()
    try:
        report = import_clari5_synthetic_report(content, file.filename)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    record_audit(db, user_id=ctx.user.id, action="SYNTHETIC_MONITORING_REPORT_IMPORTED", record_type="intelligence_demo",
                 record_ref=report["report_id"], new_value={"accepted_rows": report["counts"]["accepted_rows"], "rejected_rows": report["counts"]["rejected_rows"]},
                 details="Synthetic report parsed in memory; file and row contents not retained.")
    db.commit()
    report["cross_source_comparison"] = compare_synthetic_sources(report)
    return report


@router.get("/sample-report.csv")
def get_synthetic_sample_report(ctx: AuthContext = Depends(get_auth_context)):
    _require(ctx, REPORT_VIEW)
    body = "synthetic_data_flag,report_reference,source_alert_reference,report_date,scenario,channel,alert_count,amount_under_monitoring,currency,alert_status\n" \
        "SYNTHETIC,C5-SYN-RPT-2026-Q1,C5-SYN-ALT-001,2026-01-25,Digital channel activity,Mobile Banking,6,485000.00,ETB,Reviewed\n" \
        "SYNTHETIC,C5-SYN-RPT-2026-Q1,C5-SYN-ALT-002,2026-02-13,Unusual transfer,CBS,4,73000.00,ETB,Open\n" \
        "SYNTHETIC,C5-SYN-RPT-2026-Q1,C5-SYN-ALT-003,2026-03-10,Card activity,ATM/POS,2,840.00,USD,Escalated\n"
    return Response(content=body, media_type="text/csv", headers={"Content-Disposition": "attachment; filename=efm-fir-synthetic-clari5-report.csv"})


@router.get("/sample-report.xlsx")
def get_synthetic_sample_workbook(ctx: AuthContext = Depends(get_auth_context)):
    _require(ctx, REPORT_VIEW)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Synthetic Report"
    sheet.append(["synthetic_data_flag", "report_reference", "source_alert_reference", "report_date", "scenario", "channel", "alert_count", "amount_under_monitoring", "currency", "alert_status"])
    sheet.append(["SYNTHETIC", "C5-SYN-RPT-2026-Q1", "C5-SYN-ALT-001", "2026-01-25", "Digital channel activity", "Mobile Banking", 6, 485000, "ETB", "Reviewed"])
    sheet.append(["SYNTHETIC", "C5-SYN-RPT-2026-Q1", "C5-SYN-ALT-002", "2026-02-13", "Unusual transfer", "CBS", 4, 73000, "ETB", "Open"])
    sheet.append(["SYNTHETIC", "C5-SYN-RPT-2026-Q1", "C5-SYN-ALT-003", "2026-03-10", "Card activity", "ATM/POS", 2, 840, "USD", "Escalated"])
    stream = BytesIO()
    workbook.save(stream)
    workbook.close()
    return Response(content=stream.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": "attachment; filename=efm-fir-synthetic-clari5-report.xlsx"})
