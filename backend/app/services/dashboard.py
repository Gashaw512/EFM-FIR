"""Dashboard aggregates, computed in PostgreSQL from actual records."""
import uuid
from datetime import date

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.models import AppUser, FinancialImpact, FraudType, Incident, IncidentSource, IncidentStatus
from app.schemas.dashboard import CountPoint, CurrencyTotals, DashboardCharts, DashboardSummary, RecentIncident, RecentIncidentPage


def _conditions(start: date | None, end: date | None, fraud_type_id: uuid.UUID | None, status_id: uuid.UUID | None) -> list:
    conds = []
    detected = func.coalesce(Incident.date_detected, Incident.incident_date)
    if start:
        conds.append(detected >= start)
    if end:
        conds.append(detected <= end)
    if fraud_type_id:
        conds.append(Incident.fraud_type_id == fraud_type_id)
    if status_id:
        conds.append(Incident.status_id == status_id)
    return conds


def _apply(stmt: Select, conds: list) -> Select:
    for c in conds:
        stmt = stmt.where(c)
    return stmt


def summary(db: Session, **filters) -> DashboardSummary:
    conds = _conditions(**filters)

    by_status = _apply(
        select(IncidentStatus.name, func.count(Incident.id))
        .join(IncidentStatus, IncidentStatus.id == Incident.status_id)
        .group_by(IncidentStatus.name),
        conds,
    )
    counts = {name: n for name, n in db.execute(by_status)}

    confirmed = db.scalar(_apply(select(func.count(Incident.id)).where(Incident.is_confirmed_fraud.is_(True)), conds)) or 0

    fin = _apply(
        select(
            FinancialImpact.currency,
            func.coalesce(func.sum(FinancialImpact.total_exposure), 0),
            func.coalesce(func.sum(FinancialImpact.actual_loss), 0),
            func.coalesce(func.sum(FinancialImpact.recovered_amount), 0),
            func.coalesce(func.sum(FinancialImpact.actual_loss - FinancialImpact.recovered_amount), 0),
        ).select_from(Incident).join(FinancialImpact, FinancialImpact.incident_id == Incident.id),
        conds,
    )
    fin = fin.group_by(FinancialImpact.currency).order_by(FinancialImpact.currency)
    money = [
        CurrencyTotals(
            currency=currency,
            total_financial_exposure=format(exposure, ".2f"),
            financial_loss=format(loss, ".2f"),
            amount_recovered=format(recovered, ".2f"),
            outstanding_loss=format(outstanding, ".2f"),
        )
        for currency, exposure, loss, recovered, outstanding in db.execute(fin)
    ]

    return DashboardSummary(
        total_incidents=sum(counts.values()),
        submitted_incidents=counts.get("Submitted", 0),
        under_review_incidents=counts.get("Under Review", 0),
        under_investigation_incidents=counts.get("Under Investigation", 0),
        closed_incidents=counts.get("Closed", 0),
        confirmed_incidents=confirmed,
        financial_totals_by_currency=money,
    )


def charts(db: Session, **filters) -> DashboardCharts:
    conds = _conditions(**filters)

    month = func.to_char(func.coalesce(Incident.date_detected, Incident.incident_date), "YYYY-MM")
    monthly = db.execute(_apply(select(month, func.count(Incident.id)).group_by(month).order_by(month), conds)).all()

    by_type = db.execute(_apply(
        select(FraudType.name, func.count(Incident.id)).join(FraudType, FraudType.id == Incident.fraud_type_id)
        .group_by(FraudType.name).order_by(func.count(Incident.id).desc(), FraudType.name), conds)).all()
    severity_label = func.coalesce(Incident.severity, "Not specified")
    by_severity = db.execute(_apply(
        select(severity_label, func.count(Incident.id)).group_by(severity_label)
        .order_by(func.count(Incident.id).desc(), severity_label), conds
    )).all()
    by_status = db.execute(_apply(
        select(IncidentStatus.name, func.count(Incident.id)).join(IncidentStatus, IncidentStatus.id == Incident.status_id)
        .group_by(IncidentStatus.name).order_by(func.count(Incident.id).desc(), IncidentStatus.name), conds)).all()
    source_label = func.coalesce(IncidentSource.name, "Not specified")
    by_source = db.execute(_apply(
        select(source_label, func.count(Incident.id)).select_from(Incident)
        .outerjoin(IncidentSource, IncidentSource.id == Incident.source_id)
        .group_by(source_label).order_by(func.count(Incident.id).desc(), source_label), conds)).all()

    pts = lambda rows: [CountPoint(label=label, count=n) for label, n in rows]  # noqa: E731
    return DashboardCharts(
        monthly=pts(monthly),
        by_fraud_type=pts(by_type),
        by_severity=pts(by_severity),
        by_status=pts(by_status),
        by_source=pts(by_source),
    )


def recent_incidents(db: Session, *, page: int, page_size: int, **filters) -> RecentIncidentPage:
    conds = _conditions(**filters)
    total = db.scalar(_apply(select(func.count(Incident.id)), conds)) or 0
    stmt = _apply(
        select(
            Incident.id, Incident.incident_ref, func.coalesce(Incident.date_detected, Incident.incident_date), FraudType.name, Incident.brief_description,
            func.coalesce(FinancialImpact.actual_loss, 0), FinancialImpact.currency, IncidentStatus.name, AppUser.full_name,
        )
        .select_from(Incident)
        .join(FraudType, FraudType.id == Incident.fraud_type_id)
        .join(IncidentStatus, IncidentStatus.id == Incident.status_id)
        .join(AppUser, AppUser.id == Incident.registered_by_id)
        .outerjoin(FinancialImpact, FinancialImpact.incident_id == Incident.id),
        conds,
    )
    rows = db.execute(stmt.order_by(Incident.created_at.desc(), Incident.incident_ref.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    items = [
        RecentIncident(
            id=r[0], incident_ref=r[1], date_detected=r[2], fraud_type=r[3], brief_description=r[4],
            financial_loss=format(r[5], ".2f"), currency=r[6], status=r[7], registered_by=r[8],
        )
        for r in rows
    ]
    return RecentIncidentPage(items=items, total=total, page=page, page_size=page_size)
