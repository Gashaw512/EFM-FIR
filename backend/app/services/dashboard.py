"""Dashboard aggregates, computed in PostgreSQL from actual records."""
import uuid
from datetime import date

from sqlalchemy import Select, case, func, select
from sqlalchemy.orm import Session

from app.models import AppUser, Branch, FinancialImpact, FraudSubtype, FraudType, Incident, IncidentSource, IncidentStatus, IncidentVictim, InvestigationNote
from app.schemas.dashboard import CountPoint, CurrencyTotals, DashboardCharts, DashboardSummary, MonthlyFinancialPoint, MonthlyRecoveryPoint, RecentIncident, RecentIncidentPage


def _conditions(start: date | None = None, end: date | None = None, fraud_type_id: uuid.UUID | None = None, status_id: uuid.UUID | None = None, channel: str | None = None, severity: str | None = None, branch_id: uuid.UUID | None = None, branch_unassigned: bool = False, subtype_id: uuid.UUID | None = None, incident_ids: list[uuid.UUID] | None = None, currency: str | None = None) -> list:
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
    if channel:
        conds.append(Incident.fraud_channel == channel)
    if severity:
        conds.append(Incident.severity == severity)
    if branch_id:
        conds.append(Incident.branch_id == branch_id)
    elif branch_unassigned:
        conds.append(Incident.branch_id.is_(None))
    if subtype_id:
        conds.append(Incident.fraud_subtype_id == subtype_id)
    if currency:
        conds.append(Incident.id.in_(select(FinancialImpact.incident_id).where(FinancialImpact.currency == currency.upper())))
    if incident_ids is not None:
        conds.append(Incident.id.in_(incident_ids))
    return conds


def _apply(stmt: Select, conds: list) -> Select:
    for c in conds:
        stmt = stmt.where(c)
    return stmt


def summary(db: Session, **filters) -> DashboardSummary:
    conds = _conditions(**filters)

    by_status = _apply(
        select(func.coalesce(IncidentStatus.name, "Not recorded"), func.count(Incident.id))
        .select_from(Incident).outerjoin(IncidentStatus, IncidentStatus.id == Incident.status_id)
        .group_by(IncidentStatus.name),
        conds,
    )
    counts = {name: n for name, n in db.execute(by_status)}

    confirmed = db.scalar(_apply(select(func.count(Incident.id)).where(Incident.is_confirmed_fraud.is_(True)), conds)) or 0
    linked_victims = db.scalar(_apply(
        select(func.count(func.distinct(IncidentVictim.victim_id))).select_from(Incident)
        .join(IncidentVictim, IncidentVictim.incident_id == Incident.id), conds
    )) or 0
    affected_branches = db.scalar(_apply(
        select(func.count(func.distinct(Incident.branch_id))).where(Incident.branch_id.is_not(None)), conds
    )) or 0

    fin = _apply(
        select(
            FinancialImpact.currency,
            func.sum(case((FinancialImpact.currency.is_not(None), FinancialImpact.total_exposure), else_=None)),
            func.sum(case((FinancialImpact.currency.is_not(None), FinancialImpact.actual_loss), else_=None)),
            func.sum(case((FinancialImpact.currency.is_not(None), FinancialImpact.recovered_amount), else_=None)),
            func.sum(case((FinancialImpact.currency.is_not(None), FinancialImpact.actual_loss - FinancialImpact.recovered_amount), else_=None)),
            func.count(Incident.id).filter(
                (FinancialImpact.actual_loss.is_(None)) | (FinancialImpact.recovered_amount.is_(None)) | (FinancialImpact.currency.is_(None))
            ),
        ).select_from(Incident).outerjoin(FinancialImpact, FinancialImpact.incident_id == Incident.id),
        conds,
    )
    fin = fin.group_by(FinancialImpact.currency).order_by(FinancialImpact.currency)
    money = [
        CurrencyTotals(
            currency=currency,
            total_financial_exposure=format(exposure, ".2f") if exposure is not None else None,
            financial_loss=format(loss, ".2f") if loss is not None else None,
            amount_recovered=format(recovered, ".2f") if recovered is not None else None,
            outstanding_loss=format(outstanding, ".2f") if outstanding is not None else None,
            recovery_rate=format((recovered * 100 / loss), ".2f") if loss not in (None, 0) and recovered is not None else None,
            incomplete_amount_records=incomplete_count,
        )
        for currency, exposure, loss, recovered, outstanding, incomplete_count in db.execute(fin)
    ]

    follow_up = db.scalar(_apply(select(func.count(func.distinct(InvestigationNote.incident_id))).join(Incident, Incident.id == InvestigationNote.incident_id).where(InvestigationNote.follow_up_date <= date.today()), conds)) or 0
    open_count = db.scalar(_apply(select(func.count(Incident.id)).join(IncidentStatus, IncidentStatus.id == Incident.status_id).where(IncidentStatus.is_terminal.is_(False)), conds)) or 0
    high_critical = db.scalar(_apply(select(func.count(Incident.id)).where(Incident.severity.in_(["High", "Critical"])), conds)) or 0
    return DashboardSummary(
        total_incidents=db.scalar(_apply(select(func.count(Incident.id)), conds)) or 0,
        submitted_incidents=counts.get("Submitted", 0),
        under_review_incidents=counts.get("Under Review", 0),
        under_investigation_incidents=counts.get("Under Investigation", 0),
        closed_incidents=counts.get("Closed", 0),
        confirmed_incidents=confirmed,
        new_incidents=counts.get("Submitted", 0),
        open_incidents=open_count,
        pending_approval_incidents=counts.get("Pending Approval", 0),
        rejected_incidents=counts.get("Rejected", 0),
        high_critical_incidents=high_critical,
        awaiting_review_incidents=counts.get("Submitted", 0) + counts.get("Pending Approval", 0),
        requiring_follow_up_incidents=follow_up,
        total_linked_victims=linked_victims,
        affected_branches=affected_branches,
        financial_totals_by_currency=money,
    )


def charts(db: Session, **filters) -> DashboardCharts:
    conds = _conditions(**filters)

    month = func.to_char(func.coalesce(Incident.date_detected, Incident.incident_date), "YYYY-MM")
    monthly = db.execute(_apply(select(month, func.count(Incident.id)).where(month.is_not(None)).group_by(month).order_by(month), conds)).all()

    category_label = func.coalesce(FraudType.name, "Not recorded")
    by_type = db.execute(_apply(
        select(category_label, func.count(Incident.id)).select_from(Incident).outerjoin(FraudType, FraudType.id == Incident.fraud_type_id)
        .group_by(category_label).order_by(func.count(Incident.id).desc(), category_label), conds)).all()
    subtype_label = func.coalesce(FraudSubtype.name, "Not specified")
    by_subtype = db.execute(_apply(
        select(subtype_label, func.count(Incident.id)).select_from(Incident)
        .outerjoin(FraudSubtype, FraudSubtype.id == Incident.fraud_subtype_id)
        .group_by(subtype_label).order_by(func.count(Incident.id).desc(), subtype_label), conds
    )).all()
    severity_label = func.coalesce(Incident.severity, "Not specified")
    by_severity = db.execute(_apply(
        select(severity_label, func.count(Incident.id)).group_by(severity_label)
        .order_by(func.count(Incident.id).desc(), severity_label), conds
    )).all()
    by_status_label = func.coalesce(IncidentStatus.name, "Not recorded")
    by_status = db.execute(_apply(
        select(by_status_label, func.count(Incident.id)).select_from(Incident).outerjoin(IncidentStatus, IncidentStatus.id == Incident.status_id)
        .group_by(by_status_label).order_by(func.count(Incident.id).desc(), by_status_label), conds)).all()
    source_label = func.coalesce(IncidentSource.name, "Not specified")
    by_source = db.execute(_apply(
        select(source_label, func.count(Incident.id)).select_from(Incident)
        .outerjoin(IncidentSource, IncidentSource.id == Incident.source_id)
        .group_by(source_label).order_by(func.count(Incident.id).desc(), source_label), conds)).all()
    channel_label = func.coalesce(Incident.fraud_channel, "Not specified")
    by_channel = db.execute(_apply(select(channel_label, func.count(Incident.id)).group_by(channel_label).order_by(func.count(Incident.id).desc(), channel_label), conds)).all()
    branch_label = func.coalesce(Branch.name, "Not specified")
    by_branch = db.execute(_apply(
        select(branch_label, func.count(Incident.id)).select_from(Incident)
        .outerjoin(Branch, Branch.id == Incident.branch_id)
        .group_by(branch_label).order_by(func.count(Incident.id).desc(), branch_label), conds
    )).all()
    month_fin = db.execute(_apply(
        select(
            month,
            FinancialImpact.currency,
            func.sum(case((FinancialImpact.currency.is_not(None), FinancialImpact.actual_loss), else_=None)),
            func.sum(case((FinancialImpact.currency.is_not(None), FinancialImpact.recovered_amount), else_=None)),
        )
        .select_from(Incident).join(FinancialImpact, FinancialImpact.incident_id == Incident.id)
        .group_by(month, FinancialImpact.currency).order_by(month, FinancialImpact.currency), conds
    )).all()

    pts = lambda rows: [CountPoint(label=label, count=n) for label, n in rows]  # noqa: E731
    return DashboardCharts(
        monthly=pts(monthly),
        by_fraud_type=pts(by_type),
        by_fraud_subtype=pts(by_subtype),
        by_severity=pts(by_severity),
        by_status=pts(by_status),
        by_source=pts(by_source),
        by_channel=pts(by_channel),
        by_branch=pts(by_branch),
        monthly_financial_loss_by_currency=[
            MonthlyFinancialPoint(month=month_name, currency=currency, financial_loss=format(loss, ".2f") if loss is not None else None)
            for month_name, currency, loss, _recovered in month_fin if month_name is not None
        ],
        monthly_recovery_by_currency=[
            MonthlyRecoveryPoint(month=month_name, currency=currency, amount_recovered=format(recovered, ".2f") if recovered is not None else None)
            for month_name, currency, _loss, recovered in month_fin if month_name is not None
        ],
    )


def recent_incidents(db: Session, *, page: int, page_size: int, **filters) -> RecentIncidentPage:
    conds = _conditions(**filters)
    total = db.scalar(_apply(select(func.count(Incident.id)), conds)) or 0
    stmt = _apply(
        select(
            Incident.id, Incident.incident_ref, func.coalesce(Incident.date_detected, Incident.incident_date), FraudType.name, Incident.brief_description,
            FinancialImpact.actual_loss, FinancialImpact.currency, IncidentStatus.name, AppUser.full_name,
        )
        .select_from(Incident)
        .outerjoin(FraudType, FraudType.id == Incident.fraud_type_id)
        .outerjoin(IncidentStatus, IncidentStatus.id == Incident.status_id)
        .join(AppUser, AppUser.id == Incident.registered_by_id)
        .outerjoin(FinancialImpact, FinancialImpact.incident_id == Incident.id),
        conds,
    )
    rows = db.execute(stmt.order_by(Incident.created_at.desc(), Incident.incident_ref.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    items = [
        RecentIncident(
            id=r[0], incident_ref=r[1], date_detected=r[2], fraud_type=r[3], brief_description=r[4],
            financial_loss=format(r[5], ".2f") if r[5] is not None else None, currency=r[6], status=r[7], registered_by=r[8],
        )
        for r in rows
    ]
    return RecentIncidentPage(items=items, total=total, page=page, page_size=page_size)


def work_queues(db: Session, **filters):
    severity_filter = filters.get("severity")
    high = recent_incidents(db, page=1, page_size=5, **{**filters, "severity": "High"}).items if severity_filter in (None, "High") else []
    critical = recent_incidents(db, page=1, page_size=5, **{**filters, "severity": "Critical"}).items if severity_filter in (None, "Critical") else []
    high_critical = sorted({item.id: item for item in high + critical}.values(), key=lambda x: (x.date_detected or date.min, x.incident_ref), reverse=True)[:8]
    review_ids = list(db.scalars(select(IncidentStatus.id).where(IncidentStatus.name.in_(["Submitted", "Pending Approval"]), IncidentStatus.is_active.is_(True))))
    awaiting = []
    status_filter = filters.get("status_id")
    for status_id in review_ids:
        if status_filter and status_filter != status_id:
            continue
        awaiting.extend(recent_incidents(db, page=1, page_size=5, **{**filters, "status_id": status_id}).items)
    awaiting = sorted({item.id: item for item in awaiting}.values(), key=lambda x: (x.date_detected or date.min, x.incident_ref), reverse=True)[:8]
    due_ids = list(db.scalars(_apply(
        select(Incident.id).distinct().join(InvestigationNote, InvestigationNote.incident_id == Incident.id)
        .where(InvestigationNote.follow_up_date <= date.today()), _conditions(**filters)
    )))
    due = recent_incidents(db, page=1, page_size=8, incident_ids=due_ids, **filters).items if due_ids else []
    return {"high_critical": high_critical, "awaiting_review": awaiting, "requiring_follow_up": due}
