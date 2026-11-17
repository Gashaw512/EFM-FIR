"""Permission-checked CSV reports using the existing incident register projection."""
import csv
import io
import uuid
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_permission
from app.core.permissions import EXPORT_RECORDS
from app.db.session import get_db
from app.models import Incident
from app.services.audit import record_audit
from app.services.incidents import list_incidents
from app.services import dashboard as dashboard_service

router = APIRouter(prefix="/reports", tags=["reports"])

ReportKind = Literal["fraud_category", "fraud_type", "severity", "status", "financial", "monthly_trend", "monthly_financial"]


def _safe_cell(value: object) -> str:
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


@router.get("/incidents.csv")
def incident_register_csv(
    search: str | None = Query(default=None, max_length=100),
    date_from: date | None = None,
    date_to: date | None = None,
    category_id: uuid.UUID | None = None,
    type_id: uuid.UUID | None = None,
    severity: Literal["Low", "Medium", "High", "Critical"] | None = None,
    status_id: uuid.UUID | None = None,
    channel: str | None = Query(default=None, max_length=100),
    branch_id: uuid.UUID | None = None,
    branch_unassigned: bool = False,
    ctx: AuthContext = Depends(require_permission(EXPORT_RECORDS)),
    db: Session = Depends(get_db),
) -> Response:
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "date_from must not be after date_to")
    if branch_id and branch_unassigned:
        raise HTTPException(422, "Choose a specific responsible branch or records without a branch")
    rows = []
    page = 1
    while True:
        result = list_incidents(db, search=search, date_from=date_from, date_to=date_to,
                                category_id=category_id, type_id=type_id, severity=severity,
                                status_id=status_id, channel=channel, branch_id=branch_id,
                                branch_unassigned=branch_unassigned,
                                page=page, page_size=100,
                                sort_by="date_detected", sort_order="desc")
        rows.extend(result.items)
        if len(rows) >= result.total:
            break
        page += 1
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    export_metadata = {
        incident_id: (control_gap, external_reference)
        for incident_id, control_gap, external_reference in db.execute(
            select(Incident.id, Incident.control_gap_identified, Incident.external_reference)
            .where(Incident.id.in_([row.id for row in rows]))
        ).all()
    } if rows else {}
    writer.writerow(["Incident ID", "Detection Date", "Channel", "Fraud Category", "Fraud Type", "Severity",
                     "Brief Description", "Financial Loss", "Amount Recovered", "Net Loss", "Control Gap Identified",
                     "Currency", "Incident Status", "Incident Registered By", "Responsible Branch", "EFM Alert ID (Clari5)"])
    for row in rows:
        values = [_safe_cell(getattr(row, field)) for field in (
            "incident_ref", "date_detected", "channel", "fraud_category", "fraud_type", "severity",
            "brief_description", "financial_loss", "amount_recovered", "net_loss")]
        control_gap, external_reference = export_metadata.get(row.id, (None, None))
        values += [_safe_cell(control_gap), _safe_cell(row.currency), _safe_cell(row.status),
                   _safe_cell(row.registered_by), _safe_cell(row.responsible_branch), _safe_cell(external_reference)]
        writer.writerow(values)
    record_audit(db, user_id=ctx.user.id, action="INCIDENT_REGISTER_EXPORTED", record_type="incident_report",
                 details=f"CSV register export; rows={len(rows)}; filters_applied={sum(x is not None for x in (search,date_from,date_to,category_id,type_id,severity,status_id,channel,branch_id)) + int(branch_unassigned)}")
    db.commit()
    return Response(content="\ufeff" + output.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": "attachment; filename=efm-incident-register.csv", "Cache-Control": "no-store"})


@router.get("/summary.csv")
def summary_csv(
    group_by: ReportKind,
    start_date: date | None = None,
    end_date: date | None = None,
    fraud_type_id: uuid.UUID | None = None,
    subtype_id: uuid.UUID | None = None,
    status_id: uuid.UUID | None = None,
    channel: str | None = Query(default=None, max_length=100),
    severity: Literal["Low", "Medium", "High", "Critical"] | None = None,
    branch_id: uuid.UUID | None = None,
    branch_unassigned: bool = False,
    ctx: AuthContext = Depends(require_permission(EXPORT_RECORDS)),
    db: Session = Depends(get_db),
) -> Response:
    if start_date and end_date and start_date > end_date:
        raise HTTPException(422, "start_date must not be after end_date")
    if branch_id and branch_unassigned:
        raise HTTPException(422, "Choose a specific responsible branch or records without a branch")
    filters = {"start": start_date, "end": end_date, "fraud_type_id": fraud_type_id,
               "subtype_id": subtype_id, "status_id": status_id, "channel": channel,
                 "severity": severity, "branch_id": branch_id, "branch_unassigned": branch_unassigned}
    summary = dashboard_service.summary(db, **filters)
    charts = dashboard_service.charts(db, **filters)
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    if group_by == "financial":
        writer.writerow(["Currency", "Financial Loss", "Amount Recovered", "Outstanding Loss", "Recovery Rate"])
        writer.writerows([_safe_cell(row.currency), row.financial_loss, row.amount_recovered,
                          row.outstanding_loss, row.recovery_rate] for row in summary.financial_totals_by_currency)
    elif group_by == "monthly_financial":
        writer.writerow(["Month", "Currency", "Financial Loss"])
        writer.writerows([row.month, row.currency, row.financial_loss] for row in charts.monthly_financial_loss_by_currency)
    else:
        field = {"fraud_category": charts.by_fraud_type, "fraud_type": charts.by_fraud_subtype,
                 "severity": charts.by_severity, "status": charts.by_status,
                 "monthly_trend": charts.monthly}[group_by]
        writer.writerow(["Period" if group_by == "monthly_trend" else "Group", "Incident Count"])
        writer.writerows([_safe_cell(row.label), row.count] for row in field)
    record_audit(db, user_id=ctx.user.id, action="INCIDENT_SUMMARY_EXPORTED", record_type="incident_report",
                 record_ref=group_by, details=f"CSV grouped report; group_by={group_by}")
    db.commit()
    return Response(content="\ufeff" + output.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f"attachment; filename=efm-{group_by}-report.csv", "Cache-Control": "no-store"})
