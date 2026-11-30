import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_any_permission, require_permission
from app.core.permissions import (
    DEPARTMENT_MANAGE, DEPARTMENT_MEMBERSHIP_MANAGE, FRAUD_SCENARIO_MANAGE,
    FRAUD_SCENARIO_OWNERSHIP_MANAGE, INCIDENT_CREATE, INCIDENT_VIEW,
)
from app.db.session import get_db
from app.schemas.organization import (
    DepartmentCreate, DepartmentOut, DepartmentUpdate, MembershipCandidateOut, MembershipCreate, MembershipEnd,
    MembershipHistoryOut, MembershipOut, OwnershipChange, OwnershipHistoryOut,
    ScenarioCreate, ScenarioOut, ScenarioUpdate,
)
from app.services import organization as service

router = APIRouter(prefix="/organization", tags=["organization"])


@router.get("/membership-candidates", response_model=list[MembershipCandidateOut])
def membership_candidates(search: str | None = Query(default=None, max_length=100),
        _: AuthContext = Depends(require_permission(DEPARTMENT_MEMBERSHIP_MANAGE)), db: Session = Depends(get_db)):
    from app.models import AppUser
    from sqlalchemy import select, or_
    stmt = select(AppUser).where(AppUser.is_active.is_(True)).order_by(AppUser.full_name).limit(100)
    if search and search.strip():
        term = f"%{search.strip()}%"
        stmt = stmt.where(or_(AppUser.full_name.ilike(term), AppUser.username.ilike(term)))
    return [{"id": row.id, "username": row.username, "full_name": row.full_name} for row in db.scalars(stmt)]


@router.get("/departments", response_model=list[DepartmentOut])
def departments(search: str | None = Query(default=None, max_length=100), include_inactive: bool = False,
                ctx: AuthContext = Depends(require_any_permission(DEPARTMENT_MANAGE, DEPARTMENT_MEMBERSHIP_MANAGE,
                    FRAUD_SCENARIO_MANAGE, FRAUD_SCENARIO_OWNERSHIP_MANAGE)), db: Session = Depends(get_db)):
    if include_inactive and DEPARTMENT_MANAGE not in ctx.permissions:
        raise HTTPException(403, "Department administration permission is required to view inactive departments")
    return service.list_departments(db, search=search, include_inactive=include_inactive)


@router.get("/departments/{department_id}", response_model=DepartmentOut)
def department_detail(department_id: uuid.UUID,
        _: AuthContext = Depends(require_any_permission(DEPARTMENT_MANAGE, DEPARTMENT_MEMBERSHIP_MANAGE,
            FRAUD_SCENARIO_MANAGE, FRAUD_SCENARIO_OWNERSHIP_MANAGE)), db: Session = Depends(get_db)):
    return service.get_department(db, department_id)


@router.post("/departments", response_model=DepartmentOut, status_code=201)
def create_department(body: DepartmentCreate, ctx: AuthContext = Depends(require_permission(DEPARTMENT_MANAGE)),
                      db: Session = Depends(get_db)):
    return service.create_department(db, body, ctx.user.id)


@router.patch("/departments/{department_id}", response_model=DepartmentOut)
def update_department(department_id: uuid.UUID, body: DepartmentUpdate,
                      ctx: AuthContext = Depends(require_permission(DEPARTMENT_MANAGE)), db: Session = Depends(get_db)):
    return service.update_department(db, department_id, body, ctx.user.id)


@router.get("/departments/{department_id}/members", response_model=list[MembershipOut])
def members(department_id: uuid.UUID, include_inactive: bool = True,
            _: AuthContext = Depends(require_permission(DEPARTMENT_MEMBERSHIP_MANAGE)), db: Session = Depends(get_db)):
    return service.list_memberships(db, department_id, include_inactive=include_inactive)


@router.post("/departments/{department_id}/members", response_model=MembershipOut, status_code=201)
def add_member(department_id: uuid.UUID, body: MembershipCreate,
               ctx: AuthContext = Depends(require_permission(DEPARTMENT_MEMBERSHIP_MANAGE)), db: Session = Depends(get_db)):
    return service.add_membership(db, department_id, body.user_id, body.effective_from, body.reason, ctx.user.id)


@router.patch("/departments/{department_id}/members/{membership_id}", response_model=MembershipOut)
def end_member(department_id: uuid.UUID, membership_id: uuid.UUID, body: MembershipEnd,
               ctx: AuthContext = Depends(require_permission(DEPARTMENT_MEMBERSHIP_MANAGE)), db: Session = Depends(get_db)):
    return service.end_membership(db, department_id, membership_id, body.effective_to, body.reason, ctx.user.id)


@router.get("/departments/{department_id}/members/{membership_id}/history", response_model=list[MembershipHistoryOut])
def member_history(department_id: uuid.UUID, membership_id: uuid.UUID,
                   _: AuthContext = Depends(require_permission(DEPARTMENT_MEMBERSHIP_MANAGE)), db: Session = Depends(get_db)):
    return service.membership_history(db, department_id, membership_id)


@router.get("/scenarios/available", response_model=list[ScenarioOut])
def available_scenarios(fraud_type_id: uuid.UUID, fraud_subtype_id: uuid.UUID | None = None,
                        _: AuthContext = Depends(require_permission(INCIDENT_CREATE)), db: Session = Depends(get_db)):
    return service.available_scenarios(db, fraud_type_id, fraud_subtype_id)


@router.get("/scenarios", response_model=list[ScenarioOut])
def scenarios(search: str | None = Query(default=None, max_length=100), fraud_type_id: uuid.UUID | None = None,
              fraud_subtype_id: uuid.UUID | None = None, include_inactive: bool = False,
              ctx: AuthContext = Depends(require_any_permission(INCIDENT_VIEW, INCIDENT_CREATE, FRAUD_SCENARIO_MANAGE)),
              db: Session = Depends(get_db)):
    if include_inactive and FRAUD_SCENARIO_MANAGE not in ctx.permissions:
        raise HTTPException(403, "Scenario administration permission is required to view inactive scenarios")
    return service.list_scenarios(db, search=search, fraud_type_id=fraud_type_id,
        fraud_subtype_id=fraud_subtype_id, include_inactive=include_inactive)


@router.post("/scenarios", response_model=ScenarioOut, status_code=201)
def create_scenario(body: ScenarioCreate, ctx: AuthContext = Depends(require_permission(FRAUD_SCENARIO_MANAGE)),
                    db: Session = Depends(get_db)):
    return service.create_scenario(db, body, ctx.user.id)


@router.get("/scenarios/{scenario_id}", response_model=ScenarioOut)
def scenario_detail(scenario_id: uuid.UUID,
        _: AuthContext = Depends(require_any_permission(INCIDENT_VIEW, INCIDENT_CREATE, FRAUD_SCENARIO_MANAGE)),
        db: Session = Depends(get_db)):
    return service.get_scenario(db, scenario_id)


@router.patch("/scenarios/{scenario_id}", response_model=ScenarioOut)
def update_scenario(scenario_id: uuid.UUID, body: ScenarioUpdate,
                    ctx: AuthContext = Depends(require_permission(FRAUD_SCENARIO_MANAGE)), db: Session = Depends(get_db)):
    return service.update_scenario(db, scenario_id, body, ctx.user.id)


@router.put("/scenarios/{scenario_id}/ownership", response_model=ScenarioOut)
def set_ownership(scenario_id: uuid.UUID, body: OwnershipChange,
                  ctx: AuthContext = Depends(require_permission(FRAUD_SCENARIO_OWNERSHIP_MANAGE)),
                  db: Session = Depends(get_db)):
    return service.set_scenario_ownership(db, scenario_id, body, ctx.user.id)


@router.get("/scenarios/{scenario_id}/ownership-history", response_model=list[OwnershipHistoryOut])
def get_ownership_history(scenario_id: uuid.UUID,
        _: AuthContext = Depends(require_any_permission(INCIDENT_VIEW, FRAUD_SCENARIO_MANAGE, FRAUD_SCENARIO_OWNERSHIP_MANAGE)),
        db: Session = Depends(get_db)):
    return service.ownership_history(db, scenario_id)
