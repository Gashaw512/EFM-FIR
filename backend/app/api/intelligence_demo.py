"""Administrator-neutral synthetic demonstration endpoints using existing permissions only."""
from io import BytesIO

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response
from openpyxl import Workbook
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from io import BytesIO
from openpyxl import Workbook

from app.api.deps import AuthContext, get_auth_context
from app.db.session import get_db
from app.services.audit import record_audit
from app.services.intelligence_demo import compare_synthetic_sources, import_clari5_synthetic_report, knowledge_answer

router = APIRouter(prefix="/intelligence-demo", tags=["intelligence-demo"])
INCIDENT_VIEW = "incident.view"
INCIDENT_OVERSIGHT = "incident.oversight.view"
REPORT_VIEW = "report.view"


def _require(ctx: AuthContext, *permissions: str) -> None:
    if not ctx.permissions.intersection(permissions):
        raise HTTPException(status_code=403, detail="You do not have permission to perform this action")


class QuestionRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)


@router.post("/query")
def ask_synthetic_efm(request: QuestionRequest, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    _require(ctx, INCIDENT_VIEW, INCIDENT_OVERSIGHT)
    try:
        result = knowledge_answer(request.question, can_view_records=INCIDENT_VIEW in ctx.permissions)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    record_audit(db, user_id=ctx.user.id, action="SYNTHETIC_INTELLIGENCE_QUERY", record_type="intelligence_demo",
                 details="Synthetic fixture query; question text and result payload not retained.")
    db.commit()
    return result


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
