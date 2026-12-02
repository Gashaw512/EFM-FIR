from datetime import UTC, date, datetime, time, timedelta
import uuid
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import and_, extract, or_, select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.permissions import COORDINATION_ASSIGN, COORDINATION_CLOSE, COORDINATION_CREATE, COORDINATION_RESPOND, COORDINATION_REVIEW, COORDINATION_VIEW_ALL
from app.core.permissions import DEPARTMENT_USER
from app.models import (
    AppUser, CoordinationAssignment, CoordinationEvent, CoordinationRequest,
    CoordinationAttachment, CoordinationResponse, CoordinationReview, Department, DepartmentMembership, EvidenceObject, Incident,
)
from app.core.config import get_settings
from app.schemas.coordination import CoordinationDepartmentCount, CoordinationSummaryOut
from app.services.audit import record_audit
from app.services.organization import business_today, _window_active


def _commit(db: Session, conflict: str = "The coordination change conflicts with existing data.") -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, conflict) from exc


def _current_assignment(db: Session, request_id, *, lock: bool = False):
    stmt = select(CoordinationAssignment).where(
        CoordinationAssignment.request_id == request_id,
        CoordinationAssignment.effective_to.is_(None),
    )
    if lock:
        stmt = stmt.with_for_update()
    return db.scalar(stmt)


def _scope_clause(user_id, today: date):
    assigned_directly = select(CoordinationAssignment.request_id).join(
        DepartmentMembership, DepartmentMembership.department_id == CoordinationAssignment.department_id
    ).where(
        CoordinationAssignment.assigned_user_id == user_id,
        CoordinationAssignment.effective_to.is_(None),
        DepartmentMembership.user_id == user_id,
        DepartmentMembership.is_active.is_(True),
        DepartmentMembership.effective_from <= today,
        or_(DepartmentMembership.effective_to.is_(None), DepartmentMembership.effective_to >= today),
    )
    member_department = select(CoordinationAssignment.request_id).join(
        DepartmentMembership, DepartmentMembership.department_id == CoordinationAssignment.department_id
    ).where(
        DepartmentMembership.user_id == user_id,
        DepartmentMembership.is_active.is_(True),
        DepartmentMembership.effective_from <= today,
        or_(DepartmentMembership.effective_to.is_(None), DepartmentMembership.effective_to >= today),
        CoordinationAssignment.effective_to.is_(None),
    )
    return or_(
        CoordinationRequest.requested_by_id == user_id,
        CoordinationRequest.id.in_(assigned_directly),
        CoordinationRequest.id.in_(member_department),
    )


def _department_scope_clause(user_id, today: date):
    """Current Department Users see requests assigned to an active department they belong to.

    Keep this scope independent from the caller's permission set: a malformed or
    manually altered ``view_all`` grant must never widen a Department User's access.
    """
    return CoordinationRequest.id.in_(
        select(CoordinationAssignment.request_id)
        .join(DepartmentMembership, DepartmentMembership.department_id == CoordinationAssignment.department_id)
        .join(Department, Department.id == CoordinationAssignment.department_id)
        .where(
            CoordinationAssignment.effective_to.is_(None),
            DepartmentMembership.user_id == user_id,
            DepartmentMembership.is_active.is_(True),
            DepartmentMembership.effective_from <= today,
            or_(DepartmentMembership.effective_to.is_(None), DepartmentMembership.effective_to >= today),
            Department.is_active.is_(True),
            Department.effective_from <= today,
            or_(Department.effective_to.is_(None), Department.effective_to >= today),
        )
    )


def _visible_request(db: Session, request_id, user_id, permissions: set[str], *,
                     user_category: str | None = None, lock: bool = False):
    stmt = select(CoordinationRequest).where(CoordinationRequest.id == request_id)
    if user_category == DEPARTMENT_USER:
        stmt = stmt.where(_department_scope_clause(user_id, business_today()))
    elif COORDINATION_VIEW_ALL not in permissions:
        stmt = stmt.where(_scope_clause(user_id, business_today()))
    if lock:
        stmt = stmt.with_for_update()
    item = db.scalar(stmt)
    if item is None:
        raise HTTPException(404, "Coordination request not found")
    return item


def _event(db: Session, item: CoordinationRequest, actor_id, event: str, reason: str | None,
           previous_status: str | None, metadata: dict | None = None) -> None:
    db.add(CoordinationEvent(request_id=item.id, actor_id=actor_id, event=event,
        previous_status=previous_status, new_status=item.status, reason=reason, event_metadata=metadata))
    record_audit(db, user_id=actor_id, action=f"COORDINATION_{event}", record_type="coordination_request",
        record_ref=item.request_ref, previous_value={"status": previous_status} if previous_status else None,
        new_value={"status": item.status}, details=reason)


def _is_current_member(db: Session, department_id, user_id, when: date) -> bool:
    membership = db.scalar(select(DepartmentMembership.id).where(
        DepartmentMembership.department_id == Department.id,
        DepartmentMembership.department_id == department_id,
        DepartmentMembership.user_id == user_id,
        DepartmentMembership.is_active.is_(True),
        DepartmentMembership.effective_from <= when,
        or_(DepartmentMembership.effective_to.is_(None), DepartmentMembership.effective_to >= when),
        Department.is_active.is_(True),
        Department.effective_from <= when,
        or_(Department.effective_to.is_(None), Department.effective_to >= when),
    ).limit(1))
    return membership is not None


def _validate_department_user(db: Session, department_id, user_id, when: date) -> Department:
    department = db.get(Department, department_id)
    if department is None or not _window_active(department, when):
        raise HTTPException(422, "Select an active department effective on the assignment date.")
    if user_id:
        user = db.get(AppUser, user_id)
        if user is None or not user.is_active or not _is_current_member(db, department_id, user_id, when):
            raise HTTPException(422, "The assigned user must be an active member of the selected department.")
    return department


def _initial_routing(ownership: dict | None, department_id, permissions: set[str], reason: str | None) -> tuple[str, str]:
    """Validate normal versus exceptional manual routing and return audit values."""
    configured_ids = set()
    if ownership and not ownership.get("needs_review"):
        # Permanent ownership supplies one normal routing recommendation. Other
        # involved departments are incident-specific assignments and therefore
        # use the existing explicit exception authority and audit reason.
        configured_ids = {ownership.get("primary_department_id")} - {None}
    if department_id in configured_ids:
        return "ownership", "Initial assignment to a configured Fraud Category department."

    # Ownership is guidance for default routing and future escalation, not a
    # prerequisite for creating a request. When no usable mapping exists, the
    # authorized requester may explicitly select any active department.
    if not configured_ids and not (ownership and ownership.get("needs_review")):
        explanation = (reason or "").strip()
        return "manual", explanation or "No effective Fraud Category ownership mapping; recipient selected manually."

    # COORDINATION_ASSIGN is the existing explicit authority to route/re-route
    # requests to departments. It does not grant any additional role access.
    if COORDINATION_ASSIGN not in permissions:
        raise HTTPException(403, "Only an EFM User with department assignment authority can add this incident-specific department involvement.")
    explanation = (reason or "").strip()
    if len(explanation) < 5:
        raise HTTPException(422, "Explain why this department needs to support this incident.")
    return "exception", explanation


def selectable_departments(db: Session) -> list[dict]:
    from app.models import Department
    today = business_today()
    rows = db.scalars(select(Department).where(
        Department.is_active.is_(True), Department.effective_from <= today,
        or_(Department.effective_to.is_(None), Department.effective_to >= today),
    ).order_by(Department.name))
    return [{"id": item.id, "code": item.code, "name": item.name} for item in rows]


def department_members(db: Session, department_id) -> list[dict]:
    today = business_today()
    department = db.get(Department, department_id)
    if department is None or not _window_active(department, today):
        raise HTTPException(404, "Active department not found")
    rows = db.execute(select(AppUser.id, AppUser.username, AppUser.full_name)
        .join(DepartmentMembership, DepartmentMembership.user_id == AppUser.id)
        .where(DepartmentMembership.department_id == department_id,
            DepartmentMembership.is_active.is_(True), DepartmentMembership.effective_from <= today,
            or_(DepartmentMembership.effective_to.is_(None), DepartmentMembership.effective_to >= today),
            AppUser.is_active.is_(True)).order_by(AppUser.full_name).limit(100)).all()
    return [{"id": row.id, "username": row.username, "full_name": row.full_name} for row in rows]


def create_request(db: Session, data, actor_id, permissions: set[str], user_category: str | None = None) -> dict:
    if user_category != "EFM":
        raise HTTPException(403, "Only EFM Users can create incident-linked departmental requests.")
    if "incident.view" not in permissions:
        raise HTTPException(403, "Incident viewing permission is required to create a linked request.")
    incident = db.get(Incident, data.incident_id)
    if incident is None:
        raise HTTPException(404, "Incident not found")
    today = business_today()
    ownership = None
    if incident.fraud_type_id is not None:
        from app.services.organization import fraud_type_ownership
        # Routing guidance reflects the effective owner mapping at request
        # creation, not the historical mapping that applied on the incident date.
        ownership = fraud_type_ownership(db, incident.fraud_type_id, when=today)
    routing_mode, assignment_reason = _initial_routing(
        ownership, data.department_id, permissions, data.routing_reason,
    )
    department = _validate_department_user(db, data.department_id, data.assigned_user_id, today)
    item = CoordinationRequest(
        request_ref=f"DCR-{uuid.uuid4().hex[:12].upper()}", incident_id=incident.id,
        subject=data.subject, description=data.description, priority=data.priority,
        status="Submitted", due_date=data.due_date, requested_by_id=actor_id,
    )
    db.add(item)
    db.flush()
    assignment = CoordinationAssignment(request_id=item.id, department_id=department.id,
        assigned_user_id=data.assigned_user_id, assigned_by_id=actor_id, effective_from=datetime.now(UTC),
        due_date=data.due_date, reason=assignment_reason)
    db.add(assignment)
    _event(db, item, actor_id, "CREATED", assignment_reason, None,
           {"department_code": department.code, "assigned": bool(data.assigned_user_id),
            "routing_mode": routing_mode})
    _commit(db, "Could not create the coordination request.")
    return request_detail(db, item.id, actor_id, permissions)


def list_requests(db: Session, actor_id, permissions: set[str], *, status: str | None,
                  overdue_only: bool, page: int, page_size: int, incident_id=None,
                  due_through: date | None = None,
                  user_category: str | None = None) -> dict:
    stmt = select(CoordinationRequest).order_by(CoordinationRequest.created_at.desc())
    if incident_id is not None:
        stmt = stmt.where(CoordinationRequest.incident_id == incident_id)
    if user_category == DEPARTMENT_USER:
        stmt = stmt.where(_department_scope_clause(actor_id, business_today()))
    elif COORDINATION_VIEW_ALL not in permissions:
        stmt = stmt.where(_scope_clause(actor_id, business_today()))
    if status:
        stmt = stmt.where(CoordinationRequest.status == status)
    if overdue_only:
        stmt = stmt.where(CoordinationRequest.due_date < business_today(), CoordinationRequest.status.notin_(["Closed", "Withdrawn"]))
    if due_through:
        stmt = stmt.where(CoordinationRequest.due_date <= due_through,
            CoordinationRequest.status.notin_(["Closed", "Withdrawn"]))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    event_times = {}
    if rows:
        event_times = dict(db.execute(select(CoordinationEvent.request_id,
            func.max(CoordinationEvent.occurred_at))
            .where(CoordinationEvent.request_id.in_([row.id for row in rows]))
            .group_by(CoordinationEvent.request_id)).all())
    summaries = []
    for row in rows:
        incident = db.get(Incident, row.incident_id)
        requester = db.get(AppUser, row.requested_by_id)
        assignment = _current_assignment(db, row.id)
        department = db.get(Department, assignment.department_id) if assignment else None
        assigned = db.get(AppUser, assignment.assigned_user_id) if assignment and assignment.assigned_user_id else None
        summaries.append({"id": row.id, "request_ref": row.request_ref,
            "incident_id": None if user_category == DEPARTMENT_USER else row.incident_id,
            "incident_ref": incident.incident_ref if incident else "Unavailable", "subject": row.subject,
            "priority": row.priority, "status": row.status, "due_date": row.due_date,
            "overdue": bool(row.due_date and row.due_date < business_today() and row.status not in {"Closed", "Withdrawn"}),
            "receiving_department": department.name if department else None,
            "assigned_to": assigned.full_name if assigned else None,
            "requested_by": "EFM User" if user_category == DEPARTMENT_USER else (requester.full_name if requester else "Unavailable"),
            "created_at": row.created_at,
            "last_activity_at": event_times.get(row.id, row.updated_at or row.created_at)})
    return {"items": summaries, "total": total,
            "page": page, "page_size": page_size}


def coordination_summary(db: Session, actor_id, permissions: set[str], *,
                         user_category: str, start_date: date | None = None,
                         end_date: date | None = None) -> CoordinationSummaryOut:
    """Return scoped request workload metrics; counts are requests, not incidents."""
    business_zone = ZoneInfo(get_settings().business_timezone)
    conditions = []
    if start_date:
        start_at = datetime.combine(start_date, time.min, tzinfo=business_zone).astimezone(UTC)
        conditions.append(CoordinationRequest.created_at >= start_at)
    if end_date:
        end_at = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=business_zone).astimezone(UTC)
        conditions.append(CoordinationRequest.created_at < end_at)
    if user_category == DEPARTMENT_USER:
        conditions.append(_department_scope_clause(actor_id, business_today()))
    elif COORDINATION_VIEW_ALL not in permissions:
        conditions.append(_scope_clause(actor_id, business_today()))

    visible_ids = select(CoordinationRequest.id).where(*conditions)
    status_rows = db.execute(select(CoordinationRequest.status, func.count(CoordinationRequest.id))
        .where(CoordinationRequest.id.in_(visible_ids)).group_by(CoordinationRequest.status)).all()
    status_counts = {status: count for status, count in status_rows}
    today = business_today()
    overdue_condition = and_(CoordinationRequest.due_date < today,
        CoordinationRequest.status.notin_(["Closed", "Withdrawn"]))
    request_count = sum(status_counts.values())
    incident_count = db.scalar(select(func.count(func.distinct(CoordinationRequest.incident_id)))
        .where(CoordinationRequest.id.in_(visible_ids))) or 0
    overdue_count = db.scalar(select(func.count(CoordinationRequest.id))
        .where(CoordinationRequest.id.in_(visible_ids), overdue_condition)) or 0
    reassigned_ids = (select(CoordinationAssignment.request_id)
        .where(CoordinationAssignment.request_id.in_(visible_ids))
        .group_by(CoordinationAssignment.request_id)
        .having(func.count(CoordinationAssignment.id) > 1).subquery())
    reassigned_count = db.scalar(select(func.count()).select_from(reassigned_ids)) or 0

    first_response = (select(CoordinationResponse.request_id.label("request_id"),
        func.min(CoordinationResponse.submitted_at).label("first_response_at"))
        .where(CoordinationResponse.request_id.in_(visible_ids))
        .group_by(CoordinationResponse.request_id).subquery())
    response_seconds = db.scalar(select(func.avg(extract("epoch",
        first_response.c.first_response_at - CoordinationRequest.created_at)))
        .join(first_response, first_response.c.request_id == CoordinationRequest.id)
        .where(CoordinationRequest.id.in_(visible_ids)))
    closure_seconds = db.scalar(select(func.avg(extract("epoch",
        CoordinationRequest.closed_at - CoordinationRequest.created_at)))
        .where(CoordinationRequest.id.in_(visible_ids), CoordinationRequest.status == "Closed",
            CoordinationRequest.closed_at.is_not(None)))

    department_rows = db.execute(select(Department.name,
            func.count(CoordinationRequest.id),
            func.count(CoordinationRequest.id).filter(overdue_condition))
        .select_from(CoordinationRequest)
        .join(CoordinationAssignment, and_(CoordinationAssignment.request_id == CoordinationRequest.id,
            CoordinationAssignment.effective_to.is_(None)))
        .join(Department, Department.id == CoordinationAssignment.department_id)
        .where(CoordinationRequest.id.in_(visible_ids))
        .group_by(Department.name).order_by(Department.name).limit(200)).all()
    return CoordinationSummaryOut(
        generated_at=datetime.now(UTC), period_start=start_date, period_end=end_date,
        request_count=request_count, incident_count=incident_count,
        open_request_count=sum(count for status, count in status_counts.items() if status not in {"Closed", "Withdrawn"}),
        overdue_request_count=overdue_count,
        awaiting_department_response_count=sum(status_counts.get(status, 0) for status in
            {"Submitted", "Assigned", "In Progress", "Clarification Requested", "Reopened"}),
        awaiting_efm_review_count=status_counts.get("Response Submitted", 0),
        clarification_count=status_counts.get("Clarification Requested", 0),
        closed_request_count=status_counts.get("Closed", 0),
        reassigned_request_count=reassigned_count,
        average_first_response_days=(format(float(response_seconds) / 86400, ".2f") if response_seconds is not None else None),
        average_closure_days=(format(float(closure_seconds) / 86400, ".2f") if closure_seconds is not None else None),
        by_department=[CoordinationDepartmentCount(department=name, request_count=count,
            overdue_count=overdue) for name, count, overdue in department_rows],
    )


def request_detail(db: Session, request_id, actor_id, permissions: set[str], *, user_category: str | None = None) -> dict:
    item = _visible_request(db, request_id, actor_id, permissions, user_category=user_category)
    incident = db.get(Incident, item.incident_id)
    requester = db.get(AppUser, item.requested_by_id)
    assignments = db.scalars(select(CoordinationAssignment).where(
        CoordinationAssignment.request_id == item.id
    ).order_by(CoordinationAssignment.effective_from.desc())).all()
    current = _current_assignment(db, item.id)
    department_user = user_category == DEPARTMENT_USER
    assignment_rows = []
    for assignment in assignments:
        if department_user and (current is None or assignment.id != current.id):
            continue
        department = db.get(Department, assignment.department_id)
        assigned = db.get(AppUser, assignment.assigned_user_id) if assignment.assigned_user_id else None
        assigner = db.get(AppUser, assignment.assigned_by_id)
        assignment_rows.append({"id": assignment.id, "department_id": assignment.department_id,
            "department_name": department.name if department else "Unavailable",
            "assigned_user_name": assigned.full_name if assigned else None,
            "assigned_by": "EFM User" if department_user else (assigner.full_name if assigner else "Unavailable"),
            "effective_from": assignment.effective_from, "effective_to": assignment.effective_to,
            "due_date": assignment.due_date,
            "reason": "" if department_user else assignment.reason})
    responses = db.scalars(select(CoordinationResponse).where(
        CoordinationResponse.request_id == item.id
    ).order_by(CoordinationResponse.sequence)).all()
    response_rows = []
    for response in responses:
        if department_user and (current is None or response.assignment_id != current.id):
            continue
        author = db.get(AppUser, response.author_id)
        response_rows.append({"id": response.id, "sequence": response.sequence,
            "response": response.response_text, "author": author.full_name if author else "Unavailable",
            "submitted_at": response.submitted_at})
    visible_response_ids = {row["id"] for row in response_rows}
    attachment_stmt = select(CoordinationAttachment, EvidenceObject).join(
        EvidenceObject, EvidenceObject.id == CoordinationAttachment.evidence_id
    ).where(CoordinationAttachment.request_id == item.id)
    if department_user:
        attachment_stmt = attachment_stmt.where(
            CoordinationAttachment.response_id.is_(None) |
            CoordinationAttachment.response_id.in_(visible_response_ids or {uuid.UUID(int=0)})
        )
    attachment_rows = db.execute(attachment_stmt.order_by(CoordinationAttachment.uploaded_at)).all()
    def attachment_out(link, evidence):
        uploader = db.get(AppUser, evidence.uploaded_by_id)
        scan_message = {
            "awaiting_scan": "File is quarantined until an approved malware scanner is available.",
            "scanning": "File is quarantined while the security scan is running.",
            "clean": "Security scan passed. Download is available to authorized users.",
            "rejected": "Security scan rejected this file. Download is blocked.",
            "failed": "Security scan or file integrity check failed. Download is blocked.",
        }.get(evidence.scan_status, "File is quarantined until its security status is known.")
        return {"attachment_id": link.id, "evidence_ref": evidence.evidence_ref,
            "original_filename": evidence.original_filename, "detected_media_type": evidence.detected_media_type,
            "file_size": evidence.file_size, "sha256": evidence.sha256,
            "uploaded_by": "EFM User" if department_user and link.response_id is None else (uploader.full_name if uploader else "Unavailable"),
            "uploaded_at": link.uploaded_at, "scan_status": evidence.scan_status,
            "lifecycle_status": evidence.lifecycle_status, "scan_message": "Attachment withdrawn from the active request record." if link.withdrawn_at else scan_message, "withdrawn": link.withdrawn_at is not None,
            "can_withdraw": ((not department_user and link.response_id is None and COORDINATION_CREATE in permissions and
                (item.requested_by_id == actor_id or COORDINATION_VIEW_ALL in permissions)) or
                (department_user and COORDINATION_RESPOND in permissions and link.response_id is not None and link.uploaded_by_id == actor_id and
                 current is not None and _assignee_or_member(db, current, actor_id, business_today()))) and link.withdrawn_at is None}
    request_attachments = [attachment_out(link, evidence) for link, evidence in attachment_rows if link.response_id is None]
    attachments_by_response = {}
    for link, evidence in attachment_rows:
        if link.response_id is not None:
            attachments_by_response.setdefault(link.response_id, []).append(attachment_out(link, evidence))
    for row in response_rows:
        row["attachments"] = attachments_by_response.get(row["id"], [])
    events = db.scalars(select(CoordinationEvent).where(
        CoordinationEvent.request_id == item.id
    ).order_by(CoordinationEvent.occurred_at)).all()
    event_rows = [{"id": event.id, "event": event.event, "previous_status": event.previous_status,
        "new_status": event.new_status, "reason": None if department_user else event.reason,
        "actor": ("EFM User" if department_user else (db.get(AppUser, event.actor_id).full_name if db.get(AppUser, event.actor_id) else "Unavailable")),
        "occurred_at": event.occurred_at, "event_metadata": None if department_user else event.event_metadata} for event in events]
    latest_response = responses[-1] if responses else None
    assigned_to_self = bool(current and current.assigned_user_id == actor_id)
    is_department_member = bool(current and _is_current_member(db, current.department_id, actor_id, business_today()))
    can_respond = COORDINATION_RESPOND in permissions and is_department_member and (assigned_to_self or (current and current.assigned_user_id is None))
    independent_reviewer = bool(latest_response and item.requested_by_id != actor_id and latest_response.author_id != actor_id and not assigned_to_self)
    return {"id": item.id, "request_ref": item.request_ref,
        "incident_id": None if department_user else item.incident_id,
        "incident_ref": incident.incident_ref if incident else "Unavailable", "subject": item.subject,
        "description": item.description, "priority": item.priority, "status": item.status,
        "due_date": item.due_date, "overdue": bool(item.due_date and item.due_date < business_today() and item.status not in {"Closed", "Withdrawn"}),
        "requested_by": "EFM User" if department_user else (requester.full_name if requester else "Unavailable"), "created_at": item.created_at,
        "last_activity_at": events[-1].occurred_at if events else item.updated_at,
        "updated_at": item.updated_at, "assignments": assignment_rows, "responses": response_rows, "events": event_rows,
        "attachments": request_attachments,
        "can_respond": can_respond and item.status in {"Submitted", "Assigned", "In Progress", "Clarification Requested", "Reopened"},
        "can_review": COORDINATION_REVIEW in permissions and item.status == "Response Submitted" and independent_reviewer,
        "can_reassign": COORDINATION_ASSIGN in permissions and item.status not in {"Closed", "Withdrawn"},
        "can_close": COORDINATION_CLOSE in permissions and item.status == "Reviewed" and independent_reviewer,
        "can_reopen": COORDINATION_CLOSE in permissions and item.status == "Closed",
        "can_edit": COORDINATION_CREATE in permissions and not department_user and
            (item.requested_by_id == actor_id or COORDINATION_VIEW_ALL in permissions) and item.status not in {"Closed", "Withdrawn"},
        "can_withdraw": COORDINATION_CLOSE in permissions and COORDINATION_CREATE in permissions and not department_user and
            (item.requested_by_id == actor_id or COORDINATION_VIEW_ALL in permissions) and item.status not in {"Closed", "Withdrawn"}}


def amend_request(db: Session, request_id, data, actor_id, permissions: set[str], *, user_category: str | None = None) -> dict:
    item = _visible_request(db, request_id, actor_id, permissions, user_category=user_category, lock=True)
    if user_category != "EFM" or (item.requested_by_id != actor_id and COORDINATION_VIEW_ALL not in permissions):
        raise HTTPException(403, "Only the EFM requester or an authorized oversight user can amend this request.")
    if item.status in {"Closed", "Withdrawn"}:
        raise HTTPException(409, "A closed or withdrawn request cannot be amended.")
    responses_exist = db.scalar(select(CoordinationResponse.id).where(CoordinationResponse.request_id == item.id).limit(1)) is not None
    before = {"subject": item.subject, "description": item.description, "priority": item.priority,
        "due_date": item.due_date.isoformat() if item.due_date else None}
    item.subject, item.description, item.priority, item.due_date = data.subject, data.description, data.priority, data.due_date
    current = _current_assignment(db, item.id, lock=True)
    if current:
        current.due_date = data.due_date
    after = {"subject": item.subject, "description": item.description, "priority": item.priority,
        "due_date": item.due_date.isoformat() if item.due_date else None}
    previous = item.status
    event_name = "REQUEST_AMENDED" if responses_exist else "REQUEST_UPDATED"
    _event(db, item, actor_id, event_name, data.reason, previous,
        {"before": before, "after": after, "after_response_submitted": responses_exist})
    record_audit(db, user_id=actor_id, action=f"COORDINATION_{event_name}", record_type="coordination_request",
        record_ref=item.request_ref, previous_value=before, new_value=after, details=data.reason)
    _commit(db, "Could not save the request amendment.")
    return request_detail(db, item.id, actor_id, permissions, user_category=user_category)


def withdraw_request(db: Session, request_id, reason: str, actor_id, permissions: set[str], *, user_category: str | None = None) -> dict:
    item = _visible_request(db, request_id, actor_id, permissions, user_category=user_category, lock=True)
    if user_category != "EFM" or (item.requested_by_id != actor_id and COORDINATION_VIEW_ALL not in permissions):
        raise HTTPException(403, "Only the EFM requester or an authorized oversight user can withdraw this request.")
    if item.status in {"Closed", "Withdrawn"}:
        raise HTTPException(409, "Only an open request can be withdrawn.")
    previous = item.status
    item.status = "Withdrawn"
    _event(db, item, actor_id, "REQUEST_WITHDRAWN", reason, previous)
    _commit(db)
    return request_detail(db, item.id, actor_id, permissions, user_category=user_category)


def _assignee_or_member(db: Session, assignment: CoordinationAssignment, actor_id, when: date) -> bool:
    is_member = _is_current_member(db, assignment.department_id, actor_id, when)
    return is_member and (assignment.assigned_user_id is None or assignment.assigned_user_id == actor_id)


def reassign(db: Session, request_id, data, actor_id, permissions: set[str]) -> dict:
    item = _visible_request(db, request_id, actor_id, permissions, lock=True)
    if item.status == "Closed":
        raise HTTPException(409, "A closed request must be reopened before reassignment.")
    today = business_today()
    department = _validate_department_user(db, data.department_id, data.assigned_user_id, today)
    old = _current_assignment(db, item.id, lock=True)
    if old:
        old.effective_to = datetime.now(UTC)
    previous_status = item.status
    item.status = "Assigned"
    item.due_date = data.due_date
    db.add(CoordinationAssignment(request_id=item.id, department_id=department.id,
        assigned_user_id=data.assigned_user_id, assigned_by_id=actor_id,
        effective_from=datetime.now(UTC), due_date=data.due_date, reason=data.reason))
    _event(db, item, actor_id, "REASSIGNED", data.reason, previous_status,
        {"department_code": department.code, "assigned": bool(data.assigned_user_id)})
    _commit(db)
    return request_detail(db, item.id, actor_id, permissions)


def start_work(db: Session, request_id, actor_id, permissions: set[str], user_category: str | None = None) -> dict:
    item = _visible_request(db, request_id, actor_id, permissions, user_category=user_category, lock=True)
    assignment = _current_assignment(db, item.id, lock=True)
    if item.status not in {"Submitted", "Assigned", "Reopened"} or not assignment or not _assignee_or_member(db, assignment, actor_id, business_today()):
        raise HTTPException(403, "Only the assigned employee or a current member of the assigned department can start work.")
    previous = item.status
    item.status = "In Progress"
    _event(db, item, actor_id, "WORK_STARTED", None, previous)
    _commit(db)
    return request_detail(db, item.id, actor_id, permissions, user_category=user_category)


def submit_response(db: Session, request_id, response_text: str, actor_id, permissions: set[str], user_category: str | None = None) -> dict:
    item = _visible_request(db, request_id, actor_id, permissions, user_category=user_category, lock=True)
    assignment = _current_assignment(db, item.id, lock=True)
    if item.status not in {"In Progress", "Clarification Requested", "Reopened"} or not assignment or not _assignee_or_member(db, assignment, actor_id, business_today()):
        raise HTTPException(403, "Only the assigned employee or a current member of the assigned department can respond to this request.")
    sequence = db.scalar(select(func.max(CoordinationResponse.sequence)).where(CoordinationResponse.request_id == item.id)) or 0
    db.add(CoordinationResponse(request_id=item.id, assignment_id=assignment.id, author_id=actor_id,
        sequence=sequence + 1, response_text=response_text))
    previous = item.status
    item.status = "Response Submitted"
    _event(db, item, actor_id, "RESPONSE_SUBMITTED", None, previous, {"sequence": sequence + 1})
    _commit(db)
    return request_detail(db, item.id, actor_id, permissions, user_category=user_category)


def review_response(db: Session, request_id, decision: str, reason: str, actor_id, permissions: set[str]) -> dict:
    item = _visible_request(db, request_id, actor_id, permissions, lock=True)
    if item.status != "Response Submitted":
        raise HTTPException(409, "A submitted response is required before review.")
    response = db.scalar(select(CoordinationResponse).where(
        CoordinationResponse.request_id == item.id
    ).order_by(CoordinationResponse.sequence.desc()).limit(1))
    assignment = _current_assignment(db, item.id)
    if response is None or actor_id in {item.requested_by_id, response.author_id,
                                       assignment.assigned_user_id if assignment else None}:
        raise HTTPException(403, "A requester, assignee, or response author cannot review their own request.")
    previous = item.status
    item.status = "Reviewed" if decision == "Accepted" else "Clarification Requested"
    db.add(CoordinationReview(request_id=item.id, response_id=response.id,
        reviewer_id=actor_id, decision=decision, reason=reason))
    _event(db, item, actor_id, decision.upper().replace(" ", "_"), reason, previous,
           {"response_sequence": response.sequence})
    _commit(db)
    return request_detail(db, item.id, actor_id, permissions)


def close_request(db: Session, request_id, reason: str, actor_id, permissions: set[str]) -> dict:
    item = _visible_request(db, request_id, actor_id, permissions, lock=True)
    if item.status != "Reviewed":
        raise HTTPException(409, "Only a reviewed request can be closed.")
    latest_response = db.scalar(select(CoordinationResponse).where(
        CoordinationResponse.request_id == item.id
    ).order_by(CoordinationResponse.sequence.desc()).limit(1))
    assignment = _current_assignment(db, item.id)
    if item.requested_by_id == actor_id or (latest_response and latest_response.author_id == actor_id) or (assignment and assignment.assigned_user_id == actor_id):
        raise HTTPException(403, "The requester, response author, or assignee cannot close this request.")
    previous = item.status
    item.status = "Closed"
    item.closed_by_id = actor_id
    item.closed_at = datetime.now(UTC)
    item.closure_reason = reason
    _event(db, item, actor_id, "CLOSED", reason, previous)
    _commit(db)
    return request_detail(db, item.id, actor_id, permissions)


def reopen_request(db: Session, request_id, reason: str, actor_id, permissions: set[str]) -> dict:
    item = _visible_request(db, request_id, actor_id, permissions, lock=True)
    if item.status != "Closed":
        raise HTTPException(409, "Only a closed request can be reopened.")
    previous = item.status
    item.status = "Reopened"
    item.closed_by_id = None
    item.closed_at = None
    item.closure_reason = None
    _event(db, item, actor_id, "REOPENED", reason, previous)
    _commit(db)
    return request_detail(db, item.id, actor_id, permissions)


def escalation_draft(db: Session, request_id, actor_id, permissions: set[str]) -> dict:
    item = _visible_request(db, request_id, actor_id, permissions)
    assignment = _current_assignment(db, item.id)
    department = db.get(Department, assignment.department_id) if assignment else None
    incident = db.get(Incident, item.incident_id)
    draft = (f"Subject: Follow-up required for {item.request_ref}\n\n"
        f"Please provide an update on the departmental request linked to incident {incident.incident_ref if incident else 'Unavailable'}.\n"
        f"Request: {item.subject}\nDue date: {item.due_date.isoformat() if item.due_date else 'Not set'}\n"
        f"Receiving department: {department.name if department else 'Not assigned'}\n\n"
        "Please review the request and provide a response through EFM-FIR. This is a draft for authorized human review; no message has been sent.")
    _event(db, item, actor_id, "ESCALATION_DRAFT_PREPARED", "Draft prepared; not sent.", item.status,
        {"sent": False})
    db.commit()
    return {"request_ref": item.request_ref, "draft": draft, "sent": False}
