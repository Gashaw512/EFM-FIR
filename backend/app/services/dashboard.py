"""Dashboard aggregates, computed in PostgreSQL from actual records."""
import uuid
from datetime import date

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.models import AppUser, FinancialImpact, FraudType, Incident, IncidentSource, IncidentStatus
from app.schemas.dashboard import CountPoint, DashboardCharts, DashboardSummary, RecentIncident, RecentIncidentPage


def _conditions(start: date | None, end: date | None, fraud_type_id: uuid.UUID | None, status_id: uuid.UUID | None) -> list:
    conds = []
    if start:
        conds.append(Incident.incident_date >= start)
    if end:
        conds.append(Incident.incident_date <= end)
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
            func.coalesce(func.sum(FinancialImpact.total_exposure), 0),
            func.coalesce(func.sum(FinancialImpact.actual_loss), 0),
            func.coalesce(func.sum(FinancialImpact.recovered_amount), 0),
        ).select_from(Incident).join(FinancialImpact, FinancialImpact.incident_id == Incident.id),
        conds,
    )
    exposure, loss, recovered = db.execute(fin).one()

    return DashboardSummary(
        total_incidents=sum(counts.values()),
        submitted_incidents=counts.get("Submitted", 0),
        under_review_incidents=counts.get("Under Review", 0),
        under_investigation_incidents=counts.get("Under Investigation", 0),
        closed_incidents=counts.get("Closed", 0),
        confirmed_incidents=confirmed,
        total_financial_exposure=float(exposure),
        actual_financial_loss=float(loss),
        recovered_amount=float(recovered),
    )


def charts(db: Session, **filters) -> DashboardCharts:
    conds = _conditions(**filters)

    month = func.to_char(Incident.incident_date, "YYYY-MM")
    monthly = db.execute(_apply(select(month, func.count(Incident.id)).group_by(month).order_by(month), conds)).all()

    by_type = db.execute(_apply(
        select(FraudType.name, func.count(Incident.id)).join(FraudType, FraudType.id == Incident.fraud_type_id)
        .group_by(FraudType.name).order_by(func.count(Incident.id).desc(), FraudType.name), conds)).all()
    by_status = db.execute(_apply(
        select(IncidentStatus.name, func.count(Incident.id)).join(IncidentStatus, IncidentStatus.id == Incident.status_id)
        .group_by(IncidentStatus.name).order_by(func.count(Incident.id).desc(), IncidentStatus.name), conds)).all()
    source_label = func.coalesce(IncidentSource.name, "Not specified")
    by_source = db.execute(_apply(
        select(source_label, func.count(Incident.id)).select_from(Incident)
        .outerjoin(IncidentSource, IncidentSource.id == Incident.source_id)
        .group_by(source_label).order_by(func.count(Incident.id).desc(), source_label), conds)).all()

    pts = lambda rows: [CountPoint(label=label, count=n) for label, n in rows]  # noqa: E731
    return DashboardCharts(monthly=pts(monthly), by_fraud_type=pts(by_type), by_status=pts(by_status), by_source=pts(by_source))


def recent_incidents(db: Session, *, page: int, page_size: int, **filters) -> RecentIncidentPage:
    conds = _conditions(**filters)
    total = db.scalar(_apply(select(func.count(Incident.id)), conds)) or 0
    stmt = _apply(
        select(
            Incident.id, Incident.incident_ref, Incident.incident_date, FraudType.name, Incident.brief_description,
            func.coalesce(FinancialImpact.total_exposure, 0), FinancialImpact.currency, IncidentStatus.name, AppUser.full_name,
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
            id=r[0], incident_ref=r[1], incident_date=r[2], fraud_type=r[3], brief_description=r[4],
            total_exposure=float(r[5]), currency=r[6], status=r[7], registered_by=r[8],
        )
        for r in rows
    ]
    return RecentIncidentPage(items=items, total=total, page=page, page_size=page_size)
