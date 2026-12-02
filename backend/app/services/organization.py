from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import or_, select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import (
    AppUser, Department, DepartmentMembership, DepartmentMembershipHistory, Role, UserRole,
    FraudScenario, FraudScenarioOwnership, FraudScenarioSupportingDepartment,
    FraudSubtype, FraudType, FraudTypeOwnership, FraudTypeSupportingDepartment,
)
from app.services.audit import record_audit


def business_today() -> date:
    return datetime.now(ZoneInfo(get_settings().business_timezone)).date()


def _window_active(row, when: date) -> bool:
    return row.is_active and row.effective_from <= when and (row.effective_to is None or row.effective_to >= when)


def _windows_overlap(start_a: date, end_a: date | None, start_b: date, end_b: date | None) -> bool:
    return (end_a is None or end_a >= start_b) and (end_b is None or end_b >= start_a)


def _is_department_user(db: Session, user_id) -> bool:
    return db.scalar(select(Role.id).join(UserRole, UserRole.role_id == Role.id).where(
        UserRole.user_id == user_id, Role.category == "DEPARTMENT", Role.is_active.is_(True)
    ).limit(1)) is not None


def _has_other_active_department(db: Session, user_id, excluded_department_id, when: date) -> bool:
    return db.scalar(select(DepartmentMembership.id)
        .join(Department, Department.id == DepartmentMembership.department_id)
        .where(DepartmentMembership.user_id == user_id,
            DepartmentMembership.department_id != excluded_department_id,
            DepartmentMembership.is_active.is_(True), DepartmentMembership.effective_from <= when,
            or_(DepartmentMembership.effective_to.is_(None), DepartmentMembership.effective_to >= when),
            Department.is_active.is_(True), Department.effective_from <= when,
            or_(Department.effective_to.is_(None), Department.effective_to >= when))
        .limit(1)) is not None


def _audit(db: Session, actor_id, action: str, kind: str, ref: str, reason: str,
           previous: dict | None = None, new: dict | None = None) -> None:
    record_audit(db, user_id=actor_id, action=action, record_type=kind, record_ref=ref,
                 previous_value=previous, new_value=new, details=reason)


def _commit(db: Session, message: str):
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, message) from exc


def _ownership_summaries_by_department(db: Session, department_ids: set) -> dict:
    today = business_today()
    if not department_ids:
        return {}
    rows = db.execute(select(FraudTypeOwnership, FraudType).join(
        FraudType, FraudType.id == FraudTypeOwnership.fraud_type_id
    ).where(FraudTypeOwnership.effective_from <= today,
            or_(FraudTypeOwnership.effective_to.is_(None), FraudTypeOwnership.effective_to >= today),
            FraudType.is_active.is_(True)).order_by(FraudType.name,
                FraudTypeOwnership.effective_from.desc(), FraudTypeOwnership.created_at.desc())).all()
    ownership_ids = [mapping.id for mapping, _ in rows]
    supporting_by_owner: dict[object, set] = {}
    if ownership_ids:
        supports = db.execute(select(FraudTypeSupportingDepartment.ownership_id,
            FraudTypeSupportingDepartment.department_id).where(
                FraudTypeSupportingDepartment.ownership_id.in_(ownership_ids))).all()
        for owner_id, department_id in supports:
            supporting_by_owner.setdefault(owner_id, set()).add(department_id)
    by_type: dict[object, list[tuple[FraudTypeOwnership, FraudType, set]]] = {}
    for mapping, fraud_type in rows:
        by_type.setdefault(fraud_type.id, []).append(
            (mapping, fraud_type, supporting_by_owner.get(mapping.id, set())))
    result: dict[object, dict[str, dict[object, dict]]] = {}
    for type_id, mappings in by_type.items():
        signatures = {(mapping.primary_department_id, tuple(sorted(supports, key=str)))
                      for mapping, _, supports in mappings}
        state = "needs_review" if len(signatures) > 1 else "configured"
        fraud_type = mappings[0][1]
        for mapping, _, supports in mappings:
            if mapping.primary_department_id in department_ids:
                result.setdefault(mapping.primary_department_id, {"primary": {}, "supporting": {}})["primary"][type_id] = {
                    "id": type_id, "name": fraud_type.name, "mapping_status": state}
            for department_id in supports.intersection(department_ids):
                result.setdefault(department_id, {"primary": {}, "supporting": {}})["supporting"][type_id] = {
                    "id": type_id, "name": fraud_type.name, "mapping_status": state}
    return result


def department_record(db: Session, department: Department, ownership_summary: dict | None = None) -> dict:
    today = business_today()
    count = db.scalar(select(func.count(DepartmentMembership.id)).where(
        DepartmentMembership.department_id == department.id,
        DepartmentMembership.is_active.is_(True),
        DepartmentMembership.effective_from <= today,
        or_(DepartmentMembership.effective_to.is_(None), DepartmentMembership.effective_to >= today),
    )) or 0
    ownership_summary = ownership_summary or {"primary": {}, "supporting": {}}
    return {"id": department.id, "code": department.code, "name": department.name,
            "description": department.description, "source": department.source,
            "is_active": department.is_active, "effective_from": department.effective_from,
            "effective_to": department.effective_to, "active_member_count": count,
            "primary_fraud_types": list(ownership_summary["primary"].values()),
            "supporting_fraud_types": list(ownership_summary["supporting"].values())}


def list_departments(db: Session, *, search: str | None, include_inactive: bool,
                     include_ownership: bool = True) -> list[dict]:
    stmt = select(Department).order_by(Department.name)
    if not include_inactive:
        today = business_today()
        stmt = stmt.where(Department.is_active.is_(True), Department.effective_from <= today,
                          or_(Department.effective_to.is_(None), Department.effective_to >= today))
    if search and search.strip():
        term = f"%{search.strip()}%"
        stmt = stmt.where(Department.name.ilike(term) | Department.code.ilike(term))
    rows = list(db.scalars(stmt))
    summaries = _ownership_summaries_by_department(db, {row.id for row in rows}) if include_ownership else {}
    return [department_record(db, row, summaries.get(row.id)) for row in rows]


def get_department(db: Session, department_id) -> dict:
    item = db.get(Department, department_id)
    if item is None:
        raise HTTPException(404, "Department not found")
    return department_record(db, item, _ownership_summaries_by_department(db, {item.id}).get(item.id))


def create_department(db: Session, data, actor_id) -> dict:
    duplicate_name = db.scalar(select(Department.id).where(func.lower(Department.name) == data.name.lower()).limit(1))
    if duplicate_name:
        raise HTTPException(409, "A department with this name already exists.")
    item = Department(**data.model_dump(), created_by_id=actor_id, updated_by_id=actor_id)
    db.add(item)
    db.flush()
    _audit(db, actor_id, "DEPARTMENT_CREATED", "department", item.code,
           "Department created through administration.", new={"code": item.code, "name": item.name, "is_active": True})
    _commit(db, "A department with this code or name already exists.")
    return department_record(db, item)


def update_department(db: Session, department_id, data, actor_id) -> dict:
    item = db.get(Department, department_id)
    if item is None:
        raise HTTPException(404, "Department not found")
    changes = data.model_dump(exclude_unset=True, exclude={"reason"})
    next_start = changes.get("effective_from", item.effective_from)
    next_end = changes.get("effective_to", item.effective_to)
    if next_end is not None and next_end < next_start:
        raise HTTPException(422, "Effective end date must not precede the department start date.")
    if changes.get("name") and db.scalar(select(Department.id).where(
        Department.id != item.id, func.lower(Department.name) == changes["name"].lower()
    ).limit(1)):
        raise HTTPException(409, "A department with this name already exists.")
    previous = {key: getattr(item, key).isoformat() if isinstance(getattr(item, key), date) else getattr(item, key)
                for key in changes}
    was_active = item.is_active
    if changes.get("is_active") is False and changes.get("effective_to") is None:
        raise HTTPException(422, "Set the effective end date when deactivating a department.")
    if changes.get("is_active") is False or (next_end is not None and next_end < business_today()):
        today = business_today()
        department_user_ids = db.scalars(select(DepartmentMembership.user_id).distinct()
            .where(DepartmentMembership.department_id == item.id,
                DepartmentMembership.user_id.in_(select(UserRole.user_id).join(Role, Role.id == UserRole.role_id)
                    .where(Role.category == "DEPARTMENT", Role.is_active.is_(True))),
                DepartmentMembership.is_active.is_(True),
                DepartmentMembership.effective_from <= today,
                or_(DepartmentMembership.effective_to.is_(None), DepartmentMembership.effective_to >= today))).all()
        if any(not _has_other_active_department(db, user_id, item.id, today) for user_id in department_user_ids):
            raise HTTPException(409, "Move Department Users to another active department before deactivating this department.")
    if changes.get("is_active") is True and "effective_to" not in changes:
        changes["effective_to"] = None
    for key, value in changes.items():
        setattr(item, key, value)
    item.updated_by_id = actor_id
    action = "DEPARTMENT_DEACTIVATED" if was_active and not item.is_active else "DEPARTMENT_REACTIVATED" if not was_active and item.is_active else "DEPARTMENT_UPDATED"
    _audit(db, actor_id, action,
           "department", item.code, data.reason, previous=previous, new=changes)
    _commit(db, "Department update conflicts with an existing department or date range.")
    return department_record(db, item)


def _active_department(db: Session, department_id, when: date) -> Department:
    row = db.get(Department, department_id)
    if row is None or not _window_active(row, when):
        raise HTTPException(422, "Department is inactive or outside its effective dates.")
    return row


def list_memberships(db: Session, department_id, *, include_inactive: bool = True) -> list[dict]:
    if db.get(Department, department_id) is None:
        raise HTTPException(404, "Department not found")
    stmt = select(DepartmentMembership, AppUser).join(AppUser, AppUser.id == DepartmentMembership.user_id).where(
        DepartmentMembership.department_id == department_id
    ).order_by(DepartmentMembership.is_active.desc(), AppUser.full_name)
    today = business_today()
    output = [{"id": membership.id, "user_id": user.id, "username": user.username, "full_name": user.full_name,
             "is_active": membership.is_active and membership.effective_from <= today and (membership.effective_to is None or membership.effective_to >= today),
             "effective_from": membership.effective_from,
             "effective_to": membership.effective_to} for membership, user in db.execute(stmt)]
    return output if include_inactive else [item for item in output if item["is_active"]]


def add_membership(db: Session, department_id, user_id, effective_from: date, reason: str, actor_id) -> dict:
    department = _active_department(db, department_id, effective_from)
    user = db.scalar(select(AppUser).where(AppUser.id == user_id).with_for_update())
    if user is None or not user.is_active:
        raise HTTPException(422, "Select an active existing application user.")
    active = db.scalar(select(DepartmentMembership).where(
        DepartmentMembership.department_id == department_id,
        DepartmentMembership.user_id == user_id,
        DepartmentMembership.is_active.is_(True),
        or_(DepartmentMembership.effective_to.is_(None), DepartmentMembership.effective_to >= effective_from),
    ).with_for_update())
    if active:
        raise HTTPException(409, "This user already has an active membership in the department.")
    membership = DepartmentMembership(department_id=department.id, user_id=user.id,
        effective_from=effective_from, is_active=True, created_by_id=actor_id, updated_by_id=actor_id)
    db.add(membership)
    db.flush()
    db.add(DepartmentMembershipHistory(department_id=department.id, user_id=user.id, membership_id=membership.id,
        action="ADDED", reason=reason, previous_value=None,
        new_value={"effective_from": effective_from.isoformat(), "is_active": True}, actor_id=actor_id))
    _audit(db, actor_id, "DEPARTMENT_MEMBERSHIP_ADDED", "department_membership", str(membership.id), reason,
           new={"department_code": department.code, "user_id": str(user.id), "effective_from": effective_from.isoformat()})
    _commit(db, "Membership already exists for this department, user, and effective date.")
    return {"id": membership.id, "user_id": user.id, "username": user.username, "full_name": user.full_name,
            "is_active": True, "effective_from": membership.effective_from, "effective_to": None}


def end_membership(db: Session, department_id, membership_id, effective_to: date, reason: str, actor_id) -> dict:
    membership = db.get(DepartmentMembership, membership_id)
    if membership is None or membership.department_id != department_id:
        raise HTTPException(404, "Membership not found")
    if not membership.is_active or membership.effective_to is not None:
        raise HTTPException(409, "Membership is already inactive.")
    if effective_to < membership.effective_from:
        raise HTTPException(422, "Effective end date must not precede the membership start date.")
    if _is_department_user(db, membership.user_id) and not _has_other_active_department(
        db, membership.user_id, department_id, business_today()
    ):
        raise HTTPException(409, "Assign this Department User to another active department before ending their last membership.")
    before = {"effective_from": membership.effective_from.isoformat(), "effective_to": None, "is_active": True}
    membership.effective_to = effective_to
    # Keep the row active through a future end date. Read views compute whether
    # the membership is in effect for today's business date.
    membership.updated_by_id = actor_id
    db.add(DepartmentMembershipHistory(department_id=department_id, user_id=membership.user_id,
        membership_id=membership.id, action="ENDED", reason=reason, previous_value=before,
        new_value={"effective_from": membership.effective_from.isoformat(), "effective_to": effective_to.isoformat(), "is_active": True},
        actor_id=actor_id))
    _audit(db, actor_id, "DEPARTMENT_MEMBERSHIP_ENDED", "department_membership", str(membership.id), reason,
           previous=before, new={"effective_to": effective_to.isoformat(), "is_active": True})
    _commit(db, "Could not end this department membership.")
    user = db.get(AppUser, membership.user_id)
    return {"id": membership.id, "user_id": user.id, "username": user.username, "full_name": user.full_name,
            "is_active": effective_to >= business_today(), "effective_from": membership.effective_from, "effective_to": effective_to}


def membership_history(db: Session, department_id, membership_id) -> list[dict]:
    membership = db.get(DepartmentMembership, membership_id)
    if membership is None or membership.department_id != department_id:
        raise HTTPException(404, "Membership not found")
    rows = db.execute(select(DepartmentMembershipHistory, AppUser.full_name)
        .join(AppUser, AppUser.id == DepartmentMembershipHistory.actor_id)
        .where(DepartmentMembershipHistory.membership_id == membership_id)
        .order_by(DepartmentMembershipHistory.occurred_at.desc())).all()
    return [{"id": row.id, "action": row.action, "reason": row.reason, "previous_value": row.previous_value,
             "new_value": row.new_value, "actor": actor, "occurred_at": row.occurred_at} for row, actor in rows]


def _validate_type_pair(db: Session, fraud_type_id, fraud_subtype_id) -> tuple[FraudType, FraudSubtype | None]:
    fraud_type = db.get(FraudType, fraud_type_id)
    if fraud_type is None or not fraud_type.is_active:
        raise HTTPException(422, "Select an active existing Fraud Category.")
    subtype = db.get(FraudSubtype, fraud_subtype_id) if fraud_subtype_id else None
    if fraud_subtype_id and (subtype is None or not subtype.is_active):
        raise HTTPException(422, "Select an active existing Fraud Type.")
    if fraud_subtype_id and subtype.fraud_type_id is not None and subtype.fraud_type_id != fraud_type_id:
        raise HTTPException(422, "The selected Fraud Type belongs to a different Fraud Category.")
    return fraud_type, subtype


def _scenario_ownership(db: Session, scenario_id, when: date) -> dict:
    row = db.scalar(select(FraudScenarioOwnership).where(
        FraudScenarioOwnership.scenario_id == scenario_id,
        FraudScenarioOwnership.effective_from <= when,
        or_(FraudScenarioOwnership.effective_to.is_(None), FraudScenarioOwnership.effective_to >= when),
    ).order_by(FraudScenarioOwnership.effective_from.desc()).limit(1))
    if row is None:
        return {"primary_department_id": None, "primary_department_name": None, "supporting_departments": []}
    primary = db.get(Department, row.primary_department_id)
    support = db.execute(select(Department.id, Department.code, Department.name)
        .join(FraudScenarioSupportingDepartment, FraudScenarioSupportingDepartment.department_id == Department.id)
        .where(FraudScenarioSupportingDepartment.ownership_id == row.id).order_by(Department.name)).all()
    return {"primary_department_id": row.primary_department_id,
            "primary_department_name": primary.name if primary else None,
            "supporting_departments": [{"id": item.id, "code": item.code, "name": item.name} for item in support]}


def scenario_record(db: Session, scenario: FraudScenario, *, when: date | None = None) -> dict:
    fraud_type = db.get(FraudType, scenario.fraud_type_id)
    subtype = db.get(FraudSubtype, scenario.fraud_subtype_id) if scenario.fraud_subtype_id else None
    return {"id": scenario.id, "code": scenario.code, "name": scenario.name,
            "description": scenario.description, "fraud_type_id": scenario.fraud_type_id,
            "fraud_type_name": fraud_type.name if fraud_type else "Unavailable",
            "fraud_subtype_id": scenario.fraud_subtype_id,
            "fraud_subtype_name": subtype.name if subtype else None,
            "is_active": scenario.is_active, "effective_from": scenario.effective_from,
            "effective_to": scenario.effective_to, "handling_guidance": scenario.handling_guidance,
            **_scenario_ownership(db, scenario.id, when or business_today())}


def list_scenarios(db: Session, *, search: str | None, fraud_type_id=None, fraud_subtype_id=None,
                   include_inactive: bool = False, when: date | None = None) -> list[dict]:
    stmt = select(FraudScenario).order_by(FraudScenario.name)
    point = when or business_today()
    if not include_inactive:
        stmt = stmt.where(FraudScenario.is_active.is_(True), FraudScenario.effective_from <= point,
                          or_(FraudScenario.effective_to.is_(None), FraudScenario.effective_to >= point))
    if fraud_type_id:
        stmt = stmt.where(FraudScenario.fraud_type_id == fraud_type_id)
    if fraud_subtype_id:
        stmt = stmt.where(or_(FraudScenario.fraud_subtype_id.is_(None), FraudScenario.fraud_subtype_id == fraud_subtype_id))
    elif fraud_type_id:
        stmt = stmt.where(FraudScenario.fraud_subtype_id.is_(None))
    if search and search.strip():
        term = f"%{search.strip()}%"
        stmt = stmt.where(FraudScenario.name.ilike(term) | FraudScenario.code.ilike(term))
    return [scenario_record(db, row, when=point) for row in db.scalars(stmt)]


def get_scenario(db: Session, scenario_id) -> dict:
    item = db.get(FraudScenario, scenario_id)
    if item is None:
        raise HTTPException(404, "Fraud scenario not found")
    return scenario_record(db, item)


def create_scenario(db: Session, data, actor_id) -> dict:
    _validate_type_pair(db, data.fraud_type_id, data.fraud_subtype_id)
    scenario = FraudScenario(**data.model_dump(), created_by_id=actor_id, updated_by_id=actor_id)
    db.add(scenario)
    db.flush()
    _audit(db, actor_id, "FRAUD_SCENARIO_CREATED", "fraud_scenario", scenario.code,
           "Fraud scenario created.", new={"code": scenario.code, "name": scenario.name,
           "fraud_type_id": str(scenario.fraud_type_id), "fraud_subtype_id": str(scenario.fraud_subtype_id) if scenario.fraud_subtype_id else None})
    _commit(db, "A fraud scenario with this code already exists.")
    return scenario_record(db, scenario)


def update_scenario(db: Session, scenario_id, data, actor_id) -> dict:
    scenario = db.get(FraudScenario, scenario_id)
    if scenario is None:
        raise HTTPException(404, "Fraud scenario not found")
    changes = data.model_dump(exclude_unset=True, exclude={"reason"})
    next_type = changes.get("fraud_type_id", scenario.fraud_type_id)
    next_subtype = changes.get("fraud_subtype_id", scenario.fraud_subtype_id)
    if (next_type != scenario.fraud_type_id or next_subtype != scenario.fraud_subtype_id or
            changes.get("is_active") is True):
        _validate_type_pair(db, next_type, next_subtype)
    next_start = changes.get("effective_from", scenario.effective_from)
    next_end = changes.get("effective_to", scenario.effective_to)
    if next_end is not None and next_end < next_start:
        raise HTTPException(422, "Effective end date must not precede the scenario start date.")
    was_active = scenario.is_active
    previous = {key: str(getattr(scenario, key)) if getattr(scenario, key) is not None else None for key in changes}
    for key, value in changes.items():
        setattr(scenario, key, value)
    scenario.updated_by_id = actor_id
    action = "FRAUD_SCENARIO_DEACTIVATED" if was_active and not scenario.is_active else "FRAUD_SCENARIO_REACTIVATED" if not was_active and scenario.is_active else "FRAUD_SCENARIO_UPDATED"
    _audit(db, actor_id, action,
           "fraud_scenario", scenario.code, data.reason, previous=previous, new={k: str(v) if v is not None else None for k, v in changes.items()})
    _commit(db, "Could not update this fraud scenario.")
    return scenario_record(db, scenario)


def available_scenarios(db: Session, fraud_type_id, fraud_subtype_id=None, *, when: date | None = None) -> list[dict]:
    point = when or business_today()
    rows = list_scenarios(db, fraud_type_id=fraud_type_id, fraud_subtype_id=fraud_subtype_id, when=point)
    return [row for row in rows if row["effective_from"] <= point and (row["effective_to"] is None or row["effective_to"] >= point)]


def validate_incident_scenario(db: Session, fraud_type_id, fraud_subtype_id, scenario_id, *, when: date | None = None) -> FraudScenario | None:
    options = available_scenarios(db, fraud_type_id, fraud_subtype_id, when=when)
    if not scenario_id:
        if options:
            raise HTTPException(422, "Select a fraud scenario configured for this category and subtype.")
        return None
    scenario = db.get(FraudScenario, scenario_id)
    if scenario is None or not any(row["id"] == scenario_id for row in options):
        raise HTTPException(422, "Selected fraud scenario is inactive or does not match the category and subtype.")
    return scenario


def _active_owner_for_update(db: Session, scenario_id):
    return db.scalar(select(FraudScenarioOwnership).where(
        FraudScenarioOwnership.scenario_id == scenario_id,
        FraudScenarioOwnership.effective_to.is_(None),
    ).with_for_update())


def set_scenario_ownership(db: Session, scenario_id, data, actor_id) -> dict:
    scenario = db.scalar(select(FraudScenario).where(FraudScenario.id == scenario_id).with_for_update())
    if scenario is None:
        raise HTTPException(404, "Fraud scenario not found")
    if (not scenario.is_active or data.effective_from < scenario.effective_from or
            (scenario.effective_to and scenario.effective_to < data.effective_from)):
        raise HTTPException(422, "Ownership can only be configured for an active scenario effective on the selected date.")
    departments = {item.id: item for item in db.scalars(select(Department).where(
        Department.id.in_([data.primary_department_id, *data.supporting_department_ids])
    ))}
    if len(departments) != len(set([data.primary_department_id, *data.supporting_department_ids])):
        raise HTTPException(422, "One or more selected departments were not found.")
    for department in departments.values():
        if not _window_active(department, data.effective_from):
            raise HTTPException(422, f"Department {department.code} is inactive or not effective on the ownership start date.")
    previous = _active_owner_for_update(db, scenario.id)
    historical = db.scalars(select(FraudScenarioOwnership).where(
        FraudScenarioOwnership.scenario_id == scenario.id
    ).with_for_update()).all()
    overlapping_closed_version = any(
        row.id != (previous.id if previous else None)
        and _windows_overlap(row.effective_from, row.effective_to, data.effective_from, None)
        for row in historical
    )
    if overlapping_closed_version:
        raise HTTPException(409, "The requested ownership date overlaps a previously recorded ownership period.")
    if previous:
        if data.effective_from <= previous.effective_from:
            raise HTTPException(409, "New ownership must start after the current ownership version starts.")
        previous.effective_to = data.effective_from - timedelta(days=1)
        previous.updated_by_id = actor_id
        db.flush()
    ownership = FraudScenarioOwnership(scenario_id=scenario.id, primary_department_id=data.primary_department_id,
        effective_from=data.effective_from, change_reason=data.reason, created_by_id=actor_id, updated_by_id=actor_id)
    db.add(ownership)
    db.flush()
    for department_id in data.supporting_department_ids:
        db.add(FraudScenarioSupportingDepartment(ownership_id=ownership.id, department_id=department_id))
    _audit(db, actor_id, "FRAUD_SCENARIO_OWNERSHIP_CHANGED", "fraud_scenario", scenario.code, data.reason,
           previous={"ownership_id": str(previous.id), "effective_to": previous.effective_to.isoformat()} if previous else None,
           new={"ownership_id": str(ownership.id), "primary_department_id": str(data.primary_department_id),
                "supporting_department_ids": [str(item) for item in data.supporting_department_ids],
                "effective_from": data.effective_from.isoformat()})
    _commit(db, "Ownership dates conflict with a previously recorded scenario ownership period.")
    return scenario_record(db, scenario, when=data.effective_from)


def ownership_history(db: Session, scenario_id) -> list[dict]:
    if db.get(FraudScenario, scenario_id) is None:
        raise HTTPException(404, "Fraud scenario not found")
    records = db.scalars(select(FraudScenarioOwnership).where(
        FraudScenarioOwnership.scenario_id == scenario_id
    ).order_by(FraudScenarioOwnership.effective_from.desc())).all()
    output = []
    for record in records:
        primary = db.get(Department, record.primary_department_id)
        supporting = db.execute(select(Department.id, Department.code, Department.name)
            .join(FraudScenarioSupportingDepartment, FraudScenarioSupportingDepartment.department_id == Department.id)
            .where(FraudScenarioSupportingDepartment.ownership_id == record.id).order_by(Department.name)).all()
        actor = db.get(AppUser, record.created_by_id)
        output.append({"id": record.id, "primary_department_id": record.primary_department_id,
            "primary_department_name": primary.name if primary else "Unavailable",
            "supporting_departments": [{"id": row.id, "code": row.code, "name": row.name} for row in supporting],
            "effective_from": record.effective_from, "effective_to": record.effective_to,
            "change_reason": record.change_reason, "changed_by": actor.full_name if actor else "Unavailable",
            "created_at": record.created_at})
    return output


def scenario_for_incident(db: Session, scenario_id, incident_date: date | None) -> dict:
    if scenario_id is None:
        return {"fraud_scenario_id": None, "fraud_scenario_code": None, "fraud_scenario_name": None,
                "primary_department_name": None, "supporting_department_names": []}
    scenario = db.get(FraudScenario, scenario_id)
    if scenario is None:
        return {"fraud_scenario_id": scenario_id, "fraud_scenario_code": None, "fraud_scenario_name": "Unavailable",
                "primary_department_name": None, "supporting_department_names": []}
    summary = scenario_record(db, scenario, when=incident_date or business_today())
    return {"fraud_scenario_id": scenario.id, "fraud_scenario_code": scenario.code,
            "fraud_scenario_name": scenario.name, "primary_department_name": summary["primary_department_name"],
            "supporting_department_names": [item["name"] for item in summary["supporting_departments"]]}


def _fraud_type_owner_map(db: Session, ownership: FraudTypeOwnership) -> dict:
    primary = db.get(Department, ownership.primary_department_id)
    supporting = db.execute(select(Department.id, Department.code, Department.name)
        .join(FraudTypeSupportingDepartment, FraudTypeSupportingDepartment.department_id == Department.id)
        .where(FraudTypeSupportingDepartment.ownership_id == ownership.id)
        .order_by(Department.name)).all()
    return {
        "ownership_id": ownership.id,
        "primary_department_id": ownership.primary_department_id,
        "primary_department_name": primary.name if primary else "Unavailable",
        "supporting_departments": [{"id": row.id, "code": row.code, "name": row.name} for row in supporting],
        "effective_from": ownership.effective_from,
        "effective_to": ownership.effective_to,
        "change_reason": ownership.change_reason,
        "legacy_source": str(ownership.legacy_scenario_id) if ownership.legacy_scenario_id else None,
        "legacy_ownership_id": ownership.legacy_ownership_id,
        "created_by_id": ownership.created_by_id,
        "created_at": ownership.created_at,
    }


def _has_conflicting_owner_mappings(maps: list[dict]) -> bool:
    signatures = {
        (row["primary_department_id"], tuple(sorted(item["id"] for item in row["supporting_departments"])))
        for row in maps
    }
    return len(signatures) > 1


def fraud_type_ownership(db: Session, fraud_type_id, *, when: date | None = None) -> dict:
    fraud_type = db.get(FraudType, fraud_type_id)
    if fraud_type is None:
        raise HTTPException(404, "Fraud incident type not found")
    point = when or business_today()
    rows = db.scalars(select(FraudTypeOwnership).where(
        FraudTypeOwnership.fraud_type_id == fraud_type.id,
        FraudTypeOwnership.effective_from <= point,
        or_(FraudTypeOwnership.effective_to.is_(None), FraudTypeOwnership.effective_to >= point),
    ).order_by(FraudTypeOwnership.effective_from.desc(), FraudTypeOwnership.created_at.desc())).all()
    maps = [_fraud_type_owner_map(db, row) for row in rows]
    conflict = _has_conflicting_owner_mappings(maps)
    chosen = maps[0] if maps and not conflict else None
    return {
        "fraud_type_id": fraud_type.id,
        "fraud_type_name": fraud_type.name,
        "primary_department_id": chosen["primary_department_id"] if chosen else None,
        "primary_department_name": chosen["primary_department_name"] if chosen else None,
        "supporting_departments": chosen["supporting_departments"] if chosen else [],
        "effective_from": chosen["effective_from"] if chosen else None,
        "effective_to": chosen["effective_to"] if chosen else None,
        "needs_review": conflict,
        "legacy_mappings": [{
            "primary_department_name": row["primary_department_name"],
            "supporting_department_names": [item["name"] for item in row["supporting_departments"]],
            "legacy_source": row["legacy_source"],
        } for row in maps] if conflict else [],
    }


def fraud_type_ownership_history(db: Session, fraud_type_id) -> list[dict]:
    if db.get(FraudType, fraud_type_id) is None:
        raise HTTPException(404, "Fraud incident type not found")
    rows = db.scalars(select(FraudTypeOwnership).where(
        FraudTypeOwnership.fraud_type_id == fraud_type_id
    ).order_by(FraudTypeOwnership.effective_from.desc(), FraudTypeOwnership.created_at.desc())).all()
    output = []
    for ownership in rows:
        row = _fraud_type_owner_map(db, ownership)
        actor = db.get(AppUser, row["created_by_id"])
        output.append({
            "id": row["ownership_id"],
            "primary_department_id": row["primary_department_id"],
            "primary_department_name": row["primary_department_name"],
            "supporting_departments": row["supporting_departments"],
            "effective_from": row["effective_from"],
            "effective_to": row["effective_to"],
            "change_reason": row["change_reason"],
            "changed_by": actor.full_name if actor else "Unavailable",
            "legacy_source": row["legacy_source"],
            "created_at": row["created_at"],
        })
    return output


def set_fraud_type_ownership(db: Session, fraud_type_id, data, actor_id) -> dict:
    fraud_type = db.scalar(select(FraudType).where(FraudType.id == fraud_type_id).with_for_update())
    if fraud_type is None:
        raise HTTPException(404, "Fraud incident type not found")
    if not fraud_type.is_active:
        raise HTTPException(422, "Reactivate the fraud incident type before changing its ownership.")
    ids = ([data.primary_department_id] if data.primary_department_id is not None else []) + data.supporting_department_ids
    departments = {row.id: row for row in db.scalars(select(Department).where(Department.id.in_(ids)))}
    if len(departments) != len(set(ids)):
        raise HTTPException(422, "One or more selected departments were not found.")
    for department in departments.values():
        if not _window_active(department, data.effective_from):
            raise HTTPException(422, f"Department {department.code} is inactive or not effective on the ownership start date.")

    history = db.scalars(select(FraudTypeOwnership).where(
        FraudTypeOwnership.fraud_type_id == fraud_type.id
    ).with_for_update()).all()
    closed_ids = []
    for prior in history:
        if prior.effective_to is None:
            if data.effective_from <= prior.effective_from:
                raise HTTPException(409, "New ownership must start after the current mapping; resolve legacy mappings or choose a later effective date.")
            prior.effective_to = data.effective_from - timedelta(days=1)
            prior.updated_by_id = actor_id
            closed_ids.append(str(prior.id))
        elif _windows_overlap(prior.effective_from, prior.effective_to, data.effective_from, None):
            raise HTTPException(409, "The requested ownership date overlaps a preserved historical mapping.")

    ownership = None
    if data.primary_department_id is not None:
        ownership = FraudTypeOwnership(
            fraud_type_id=fraud_type.id,
            primary_department_id=data.primary_department_id,
            effective_from=data.effective_from,
            change_reason=data.reason,
            created_by_id=actor_id,
            updated_by_id=actor_id,
        )
        db.add(ownership)
        db.flush()
        for department_id in data.supporting_department_ids:
            db.add(FraudTypeSupportingDepartment(ownership_id=ownership.id, department_id=department_id))
    _audit(db, actor_id, "FRAUD_TYPE_OWNERSHIP_CHANGED", "fraud_type", fraud_type.name, data.reason,
        previous={"ownership_ids_closed": closed_ids},
          new={"ownership_id": str(ownership.id) if ownership else None, "primary_department_id": str(data.primary_department_id) if data.primary_department_id else None,
             "supporting_department_ids": [str(item) for item in data.supporting_department_ids],
             "effective_from": data.effective_from.isoformat()})
    _commit(db, "Ownership dates conflict with an existing fraud-type mapping.")
    return fraud_type_ownership(db, fraud_type.id, when=data.effective_from)
