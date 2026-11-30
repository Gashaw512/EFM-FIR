"""Permission-checked CSV reports using the existing incident register projection."""
import csv
import io
import uuid
from datetime import UTC, date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import and_, func, literal, select, union
from sqlalchemy.orm import aliased
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_permission
from app.core.permissions import COORDINATION_VIEW, ENTITY_VIEW, EXPORT_RECORDS, INDICATOR_SEARCH, REPORT_VIEW, VICTIM_VIEW
from app.db.session import get_db
from app.models import (
    Branch, Entity, FraudSubtype, FraudType, HistoricalIndicator, Incident, IncidentEntity,
    IncidentIndicator, IncidentStatus, IncidentVictim, EntityIndicator, VictimIndicator, FinancialImpact, Victim,
)
from app.services.field_crypto import decrypt_field, mask_identifier
from app.services.audit import record_audit
from app.services.incidents import list_incidents
from app.services import dashboard as dashboard_service
from app.services import coordination as coordination_service

router = APIRouter(prefix="/reports", tags=["reports"])

ReportKind = Literal["fraud_category", "fraud_type", "branch", "severity", "status", "financial", "monthly_trend", "monthly_financial", "monthly_recovery"]
MAX_HISTORY_EXPORT_ROWS = 20000


def _csv_response(content: str, filename: str) -> Response:
    generated_at = datetime.now(UTC).isoformat()
    return Response(content="\ufeff" + content, media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f"attachment; filename={filename}",
                             "Cache-Control": "no-store", "X-Report-Generated-At": generated_at})


def _safe_cell(value: object) -> str:
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def _history_rows(db: Session, statement):
    rows = db.execute(statement.limit(MAX_HISTORY_EXPORT_ROWS + 1)).all()
    if len(rows) > MAX_HISTORY_EXPORT_ROWS:
        raise HTTPException(413, "This export exceeds 20,000 rows. Narrow the filters and try again.")
    return rows


def _indicator_incident_links():
    """Recorded incident links direct or inherited through linked entity/victim profiles."""
    return union(
        select(IncidentIndicator.indicator_id.label("indicator_id"), IncidentIndicator.incident_id.label("incident_id")),
        select(EntityIndicator.indicator_id, IncidentEntity.incident_id)
        .join(IncidentEntity, IncidentEntity.entity_id == EntityIndicator.entity_id),
        select(VictimIndicator.indicator_id, IncidentVictim.incident_id)
        .join(IncidentVictim, IncidentVictim.victim_id == VictimIndicator.victim_id),
    ).subquery("indicator_incident_links")


def _filtered_incident(incident, *, date_from, date_to, category_id, subtype_id, status_id, branch_id, branch_unassigned,
                       channel=None, severity=None, currency=None):
    detected = func.coalesce(incident.date_detected, incident.incident_date)
    filters = []
    if date_from:
        filters.append(detected >= date_from)
    if date_to:
        filters.append(detected <= date_to)
    if category_id:
        filters.append(incident.fraud_type_id == category_id)
    if subtype_id:
        filters.append(incident.fraud_subtype_id == subtype_id)
    if status_id:
        filters.append(incident.status_id == status_id)
    if channel:
        filters.append(incident.fraud_channel == channel)
    if severity:
        filters.append(incident.severity == severity)
    if currency:
        filters.append(incident.id.in_(select(FinancialImpact.incident_id).where(FinancialImpact.currency == currency.upper())))
    if branch_id:
        filters.append(incident.branch_id == branch_id)
    elif branch_unassigned:
        filters.append(incident.branch_id.is_(None))
    return filters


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
    currency: str | None = Query(default=None, min_length=3, max_length=3, pattern=r"^[A-Za-z]{3}$"),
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
                                status_id=status_id, channel=channel, currency=currency, branch_id=branch_id,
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
        incident_id: (control_gap, external_reference, amount_involved)
        for incident_id, control_gap, external_reference, amount_involved in db.execute(
            select(Incident.id, Incident.control_gap_identified, Incident.external_reference, FinancialImpact.total_exposure)
            .join(FinancialImpact, FinancialImpact.incident_id == Incident.id)
            .where(Incident.id.in_([row.id for row in rows]))
        ).all()
    } if rows else {}
    writer.writerow(["Incident ID", "Detection Date", "Channel", "Fraud Category", "Fraud Type", "Severity",
                     "Brief Description", "Amount Involved", "Financial Loss", "Amount Recovered", "Net Loss", "Control Gap Identified",
                     "Currency", "Incident Status", "Incident Registered By", "Responsible Branch", "EFM Alert ID (Clari5)"])
    for row in rows:
        values = [_safe_cell(getattr(row, field)) for field in (
            "incident_ref", "date_detected", "channel", "fraud_category", "fraud_type", "severity",
            "brief_description")]
        control_gap, external_reference, amount_involved = export_metadata.get(row.id, (None, None, None))
        values += [_safe_cell(amount_involved), _safe_cell(row.financial_loss), _safe_cell(row.amount_recovered),
                   _safe_cell(row.net_loss), _safe_cell(control_gap), _safe_cell(row.currency), _safe_cell(row.status),
                   _safe_cell(row.registered_by), _safe_cell(row.responsible_branch), _safe_cell(external_reference)]
        writer.writerow(values)
    record_audit(db, user_id=ctx.user.id, action="INCIDENT_REGISTER_EXPORTED", record_type="incident_report",
                 details=f"CSV register export; rows={len(rows)}; filters_applied={sum(x is not None for x in (search,date_from,date_to,category_id,type_id,severity,status_id,channel,branch_id)) + int(branch_unassigned)}")
    db.commit()
    return _csv_response(output.getvalue(), "efm-incident-register.csv")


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
    currency: str | None = Query(default=None, min_length=3, max_length=3, pattern=r"^[A-Za-z]{3}$"),
    ctx: AuthContext = Depends(require_permission(EXPORT_RECORDS)),
    db: Session = Depends(get_db),
) -> Response:
    if start_date and end_date and start_date > end_date:
        raise HTTPException(422, "start_date must not be after end_date")
    if branch_id and branch_unassigned:
        raise HTTPException(422, "Choose a specific responsible branch or records without a branch")
    filters = {"start": start_date, "end": end_date, "fraud_type_id": fraud_type_id,
               "subtype_id": subtype_id, "status_id": status_id, "channel": channel,
                 "severity": severity, "branch_id": branch_id, "branch_unassigned": branch_unassigned,
               "currency": currency}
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
    elif group_by == "monthly_recovery":
        writer.writerow(["Month", "Currency", "Amount Recovered"])
        writer.writerows([row.month, row.currency, row.amount_recovered] for row in charts.monthly_recovery_by_currency)
    else:
        field = {"fraud_category": charts.by_fraud_type, "fraud_type": charts.by_fraud_subtype,
                 "branch": charts.by_branch,
                 "severity": charts.by_severity, "status": charts.by_status,
                 "monthly_trend": charts.monthly}[group_by]
        writer.writerow(["Period" if group_by == "monthly_trend" else "Group", "Incident Count"])
        writer.writerows([_safe_cell(row.label), row.count] for row in field)
    record_audit(db, user_id=ctx.user.id, action="INCIDENT_SUMMARY_EXPORTED", record_type="incident_report",
                 record_ref=group_by, details=f"CSV grouped report; group_by={group_by}")
    db.commit()
    return _csv_response(output.getvalue(), f"efm-{group_by}-report.csv")


@router.get("/coordination.csv")
def coordination_csv(start_date: date | None = None, end_date: date | None = None,
        ctx: AuthContext = Depends(require_permission(EXPORT_RECORDS)), db: Session = Depends(get_db)) -> Response:
    if REPORT_VIEW not in ctx.permissions or COORDINATION_VIEW not in ctx.permissions:
        raise HTTPException(403, "Coordination report and request-view permissions are required")
    if ctx.user_category not in {"EFM", "DEPARTMENT"}:
        raise HTTPException(403, "A valid organizational user category is required")
    if start_date and end_date and start_date > end_date:
        raise HTTPException(422, "start_date must not be after end_date")
    report = coordination_service.coordination_summary(db, ctx.user.id, ctx.permissions,
        user_category=ctx.user_category, start_date=start_date, end_date=end_date)
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["Metric", "Department", "Request Count", "Overdue Count", "Value", "Unit"])
    writer.writerow(["Reporting period", "Requests created within this period; current workflow state as of generation.", "", "", "", ""])
    writer.writerow(["Period start", "", "", "", report.period_start or "All available", ""])
    writer.writerow(["Period end", "", "", "", report.period_end or "All available", ""])
    writer.writerow(["Generated at (UTC)", "", "", "", report.generated_at.isoformat(), ""])
    writer.writerow([])
    metrics = [
        ("Requests", report.request_count, "count"),
        ("Distinct linked incidents", report.incident_count, "incident count"),
        ("Open requests", report.open_request_count, "count"),
        ("Overdue requests", report.overdue_request_count, "count"),
        ("Awaiting department response", report.awaiting_department_response_count, "count"),
        ("Awaiting EFM review", report.awaiting_efm_review_count, "count"),
        ("Clarification requested", report.clarification_count, "count"),
        ("Closed requests", report.closed_request_count, "count"),
        ("Reassigned requests", report.reassigned_request_count, "count"),
        ("Average first response", report.average_first_response_days, "calendar days"),
        ("Average closure turnaround", report.average_closure_days, "calendar days"),
    ]
    for name, value, unit in metrics:
        writer.writerow([name, "", value if unit == "count" else "", "", value if unit != "count" else "", unit])
    for item in report.by_department:
        writer.writerow(["Current assignment workload", _safe_cell(item.department), item.request_count,
                         item.overdue_count, "", "requests"])
    record_audit(db, user_id=ctx.user.id, action="COORDINATION_REPORT_EXPORTED",
        record_type="coordination_report", details=f"Scoped request summary; rows={len(report.by_department)}")
    db.commit()
    response = _csv_response(output.getvalue(), "efm-coordination-summary.csv")
    response.headers["X-Report-Generated-At"] = report.generated_at.isoformat()
    return response


@router.get("/history.csv")
def historical_relationship_csv(
    report: Literal["victim", "entity", "indicator", "cross_incident"],
    date_from: date | None = None,
    date_to: date | None = None,
    category_id: uuid.UUID | None = None,
    subtype_id: uuid.UUID | None = None,
    status_id: uuid.UUID | None = None,
    branch_id: uuid.UUID | None = None,
    branch_unassigned: bool = False,
    channel: str | None = Query(default=None, max_length=100),
    severity: Literal["Low", "Medium", "High", "Critical"] | None = None,
    currency: str | None = Query(default=None, min_length=3, max_length=3, pattern=r"^[A-Za-z]{3}$"),
    ctx: AuthContext = Depends(require_permission(EXPORT_RECORDS)),
    db: Session = Depends(get_db),
) -> Response:
    """Export recorded historical links; never infer responsibility from an association."""
    if REPORT_VIEW not in ctx.permissions:
        raise HTTPException(403, "Report access is required")
    required = {"victim": {VICTIM_VIEW}, "entity": {ENTITY_VIEW}, "indicator": {INDICATOR_SEARCH},
                "cross_incident": {VICTIM_VIEW, ENTITY_VIEW, INDICATOR_SEARCH}}
    if not required[report].issubset(ctx.permissions):
        raise HTTPException(403, "You do not have permission to export this historical information")
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "date_from must not be after date_to")
    if branch_id and branch_unassigned:
        raise HTTPException(422, "Choose a specific responsible branch or records without a branch")

    output = io.StringIO(newline="")
    writer = csv.writer(output)
    filters = {"date_from": date_from, "date_to": date_to, "category_id": category_id,
               "subtype_id": subtype_id, "status_id": status_id, "branch_id": branch_id,
               "branch_unassigned": branch_unassigned, "channel": channel, "severity": severity,
               "currency": currency}

    if report == "victim":
        writer.writerow(["Victim Reference", "Associated Incident Count", "Incident Registry ID", "Fraud Category",
                         "Fraud Type", "Detection Date", "Responsible Branch", "Information scope"])
        stmt = (select(Victim.victim_ref, func.count(IncidentVictim.incident_id).over(partition_by=Victim.id),
                       Incident.incident_ref, FraudType.name, FraudSubtype.name,
                       func.coalesce(Incident.date_detected, Incident.incident_date), Branch.name)
                .select_from(IncidentVictim).join(Victim, Victim.id == IncidentVictim.victim_id)
                .join(Incident, Incident.id == IncidentVictim.incident_id)
                .outerjoin(FraudType, FraudType.id == Incident.fraud_type_id)
                .outerjoin(FraudSubtype, FraudSubtype.id == Incident.fraud_subtype_id)
                .outerjoin(Branch, Branch.id == Incident.branch_id)
                .where(*_filtered_incident(Incident, **filters))
                .order_by(Victim.victim_ref, Incident.incident_ref))
        writer.writerows([[_safe_cell(ref), count, _safe_cell(incident_ref), _safe_cell(category),
                           _safe_cell(subtype), detected, _safe_cell(branch), "Profile details excluded"]
                          for ref, count, incident_ref, category, subtype, detected, branch in _history_rows(db, stmt)])
    elif report == "entity":
        writer.writerow(["Entity Reference", "Entity Type", "Incident Association Status", "Relationship Type",
                         "Incident Registry ID", "Fraud Category", "Fraud Type", "Detection Date", "Responsible Branch",
                         "Information scope"])
        stmt = (select(Entity.entity_ref, Entity.entity_type, IncidentEntity.association_status, IncidentEntity.role,
                       Incident.incident_ref, FraudType.name, FraudSubtype.name,
                       func.coalesce(Incident.date_detected, Incident.incident_date), Branch.name)
                .select_from(IncidentEntity).join(Entity, Entity.id == IncidentEntity.entity_id)
                .join(Incident, Incident.id == IncidentEntity.incident_id)
                .outerjoin(FraudType, FraudType.id == Incident.fraud_type_id)
                .outerjoin(FraudSubtype, FraudSubtype.id == Incident.fraud_subtype_id)
                .outerjoin(Branch, Branch.id == Incident.branch_id)
                .where(*_filtered_incident(Incident, **filters))
                .order_by(Entity.entity_ref, Incident.incident_ref))
        writer.writerows([[_safe_cell(ref), kind, status, _safe_cell(role), _safe_cell(incident_ref),
                           _safe_cell(category), _safe_cell(subtype), detected, _safe_cell(branch),
                           "Personal identifiers and notes excluded"]
                          for ref, kind, status, role, incident_ref, category, subtype, detected, branch in _history_rows(db, stmt)])
    elif report == "indicator":
        indicator_links = _indicator_incident_links()
        writer.writerow(["Indicator Type", "Masked Indicator", "Incident Registry ID", "Fraud Category", "Fraud Type",
                         "Detection Date", "Responsible Branch", "Information scope"])
        stmt = (select(HistoricalIndicator.indicator_type, HistoricalIndicator.value_encrypted, Incident.incident_ref,
                       FraudType.name, FraudSubtype.name, func.coalesce(Incident.date_detected, Incident.incident_date), Branch.name)
                .select_from(indicator_links).join(HistoricalIndicator, HistoricalIndicator.id == indicator_links.c.indicator_id)
                .join(Incident, Incident.id == indicator_links.c.incident_id)
                .outerjoin(FraudType, FraudType.id == Incident.fraud_type_id)
                .outerjoin(FraudSubtype, FraudSubtype.id == Incident.fraud_subtype_id)
                .outerjoin(Branch, Branch.id == Incident.branch_id)
                .where(*_filtered_incident(Incident, **filters))
                .order_by(HistoricalIndicator.indicator_type, Incident.incident_ref))
        rows = _history_rows(db, stmt)
        writer.writerows([[kind, mask_identifier(kind, decrypt_field(encrypted)), _safe_cell(incident_ref),
                           _safe_cell(category), _safe_cell(subtype), detected, _safe_cell(branch),
                           "Full indicator values excluded"]
                          for kind, encrypted, incident_ref, category, subtype, detected, branch in rows])
    else:
        writer.writerow(["Shared Record Type", "Record Reference", "Relationship", "Incident Registry ID",
                         "Detection Date", "Fraud Category", "Fraud Type", "Responsible Branch",
                         "Related Incident ID", "Related Detection Date"])
        definitions = (
            ("Victim", IncidentVictim, Victim, "victim_id", Victim.victim_ref, "Shared victim record", None),
            ("Person or organization", IncidentEntity, Entity, "entity_id", Entity.entity_ref, "Shared profile association", None),
            ("Indicator", IncidentIndicator, HistoricalIndicator, "indicator_id", HistoricalIndicator.indicator_type, "Shared indicator association", HistoricalIndicator.value_encrypted),
        )
        for label, link_model, profile_model, profile_key, profile_label, relationship, encrypted_column in definitions:
            if label == "Indicator":
                links = _indicator_incident_links()
                first_link, second_link = aliased(links), aliased(links)
                first_incident, second_incident = aliased(Incident), aliased(Incident)
                first_date = func.coalesce(first_incident.date_detected, first_incident.incident_date)
                second_date = func.coalesce(second_incident.date_detected, second_incident.incident_date)
                query = (select(HistoricalIndicator.indicator_type, HistoricalIndicator.value_encrypted,
                                first_incident.incident_ref, first_date, FraudType.name, FraudSubtype.name,
                                Branch.name, second_incident.incident_ref, second_date)
                         .select_from(first_link)
                         .join(second_link, first_link.c.indicator_id == second_link.c.indicator_id)
                         .join(first_incident, first_incident.id == first_link.c.incident_id)
                         .join(second_incident, second_incident.id == second_link.c.incident_id)
                         .join(HistoricalIndicator, HistoricalIndicator.id == first_link.c.indicator_id)
                         .outerjoin(FraudType, FraudType.id == first_incident.fraud_type_id)
                         .outerjoin(FraudSubtype, FraudSubtype.id == first_incident.fraud_subtype_id)
                         .outerjoin(Branch, Branch.id == first_incident.branch_id)
                         .where(first_incident.id < second_incident.id,
                                *_filtered_incident(first_incident, **filters),
                                *_filtered_incident(second_incident, **filters))
                         .order_by(HistoricalIndicator.indicator_type, first_incident.incident_ref,
                                   second_incident.incident_ref))
                for _kind, encrypted, incident_ref, detected, category, subtype, branch, related_ref, related_date in _history_rows(db, query):
                    record_ref = mask_identifier("indicator", decrypt_field(encrypted))
                    writer.writerow([label, _safe_cell(record_ref), relationship, _safe_cell(incident_ref), detected,
                                     _safe_cell(category), _safe_cell(subtype), _safe_cell(branch),
                                     _safe_cell(related_ref), related_date])
                continue

            first_link, second_link = aliased(link_model), aliased(link_model)
            first_incident, second_incident = aliased(Incident), aliased(Incident)
            first_date = func.coalesce(first_incident.date_detected, first_incident.incident_date)
            second_date = func.coalesce(second_incident.date_detected, second_incident.incident_date)
            encrypted_value = encrypted_column if encrypted_column is not None else literal(None)
            query = (select(profile_label, encrypted_value, first_incident.incident_ref, first_date,
                            FraudType.name, FraudSubtype.name, Branch.name, second_incident.incident_ref, second_date)
                     .select_from(first_link)
                     .join(second_link, getattr(first_link, profile_key) == getattr(second_link, profile_key))
                     .join(first_incident, first_incident.id == first_link.incident_id)
                     .join(second_incident, second_incident.id == second_link.incident_id)
                     .join(profile_model, profile_model.id == getattr(first_link, profile_key))
                     .outerjoin(FraudType, FraudType.id == first_incident.fraud_type_id)
                     .outerjoin(FraudSubtype, FraudSubtype.id == first_incident.fraud_subtype_id)
                     .outerjoin(Branch, Branch.id == first_incident.branch_id)
                     .where(first_incident.id < second_incident.id,
                            *_filtered_incident(first_incident, **filters),
                            *_filtered_incident(second_incident, **filters))
                     .order_by(profile_label, first_incident.incident_ref, second_incident.incident_ref))
            for reference, encrypted, incident_ref, detected, category, subtype, branch, related_ref, related_date in _history_rows(db, query):
                record_ref = mask_identifier(reference, decrypt_field(encrypted)) if encrypted_column else reference
                writer.writerow([label, _safe_cell(record_ref), relationship, _safe_cell(incident_ref), detected,
                                 _safe_cell(category), _safe_cell(subtype), _safe_cell(branch), _safe_cell(related_ref), related_date])

    record_audit(db, user_id=ctx.user.id, action="HISTORICAL_RELATIONSHIP_EXPORTED", record_type="historical_report",
                 record_ref=report, details="Historical associations export; personal fields omitted and indicators masked")
    db.commit()
    return _csv_response(output.getvalue(), f"efm-{report}-history.csv")
