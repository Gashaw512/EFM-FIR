from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
import uuid

from app.api.deps import AuthContext, require_permission, require_any_permission
from app.core.permissions import (
    COORDINATION_ASSIGN, COORDINATION_CLOSE, COORDINATION_CREATE, COORDINATION_RESPOND,
    COORDINATION_REVIEW, COORDINATION_VIEW, DEPARTMENT_USER, EFM_USER,
)
from app.db.session import get_db
from app.schemas.coordination import (
    CoordinationAction, CoordinationAssignmentChange, CoordinationCreate,
    CoordinationDepartmentOut, CoordinationMemberOut, CoordinationRequestOut,
    CoordinationRequestPageOut,
    CoordinationResponseCreate, CoordinationReviewCreate,
)
from app.services import coordination as service

router = APIRouter(prefix="/coordination/requests", tags=["coordination"])


@router.get("/references/departments", response_model=list[CoordinationDepartmentOut])
def department_choices(ctx: AuthContext = Depends(require_any_permission(COORDINATION_CREATE, COORDINATION_ASSIGN)),
                       db: Session = Depends(get_db)):
    if ctx.user_category != EFM_USER:
        raise HTTPException(403, "Only EFM Users can assign a request to a department.")
    return service.selectable_departments(db)


@router.get("/references/departments/{department_id}/members", response_model=list[CoordinationMemberOut])
def department_member_choices(department_id: uuid.UUID,
        ctx: AuthContext = Depends(require_any_permission(COORDINATION_CREATE, COORDINATION_ASSIGN)),
        db: Session = Depends(get_db)):
    if ctx.user_category != EFM_USER:
        raise HTTPException(403, "Only EFM Users can assign a request to a department member.")
    return service.department_members(db, department_id)


@router.get("", response_model=CoordinationRequestPageOut)
def list_requests(status: str | None = Query(default=None, max_length=32), overdue_only: bool = False,
        incident_id: uuid.UUID | None = None, page: int = Query(default=1, ge=1), page_size: int = Query(default=20, ge=1, le=100),
        ctx: AuthContext = Depends(require_permission(COORDINATION_VIEW)), db: Session = Depends(get_db)):
    if ctx.user_category not in {EFM_USER, DEPARTMENT_USER}:
        raise HTTPException(403, "A valid organizational user category is required.")
    allowed = {"Submitted", "Assigned", "In Progress", "Response Submitted", "Clarification Requested", "Reviewed", "Closed", "Reopened"}
    if status and status not in allowed:
        raise HTTPException(422, "Unknown coordination request status.")
    return service.list_requests(db, ctx.user.id, ctx.permissions, status=status,
        overdue_only=overdue_only, page=page, page_size=page_size, incident_id=incident_id,
        user_category=ctx.user_category)


@router.post("", response_model=CoordinationRequestOut, status_code=201)
def create_request(body: CoordinationCreate, ctx: AuthContext = Depends(require_permission(COORDINATION_CREATE)),
                   db: Session = Depends(get_db)):
    if ctx.user_category != EFM_USER:
        raise HTTPException(403, "Only EFM Users can create incident-linked departmental requests.")
    return service.create_request(db, body, ctx.user.id, ctx.permissions, ctx.user_category)


@router.get("/{request_id}", response_model=CoordinationRequestOut)
def request_detail(request_id: uuid.UUID, ctx: AuthContext = Depends(require_permission(COORDINATION_VIEW)),
                   db: Session = Depends(get_db)):
    if ctx.user_category not in {EFM_USER, DEPARTMENT_USER}:
        raise HTTPException(403, "A valid organizational user category is required.")
    return service.request_detail(db, request_id, ctx.user.id, ctx.permissions, user_category=ctx.user_category)


@router.post("/{request_id}/assign", response_model=CoordinationRequestOut)
def assign(request_id: uuid.UUID, body: CoordinationAssignmentChange,
           ctx: AuthContext = Depends(require_permission(COORDINATION_ASSIGN)), db: Session = Depends(get_db)):
    if ctx.user_category != EFM_USER:
        raise HTTPException(403, "Only EFM Users can reassign requests.")
    return service.reassign(db, request_id, body, ctx.user.id, ctx.permissions)


@router.post("/{request_id}/start", response_model=CoordinationRequestOut)
def start(request_id: uuid.UUID, ctx: AuthContext = Depends(require_permission(COORDINATION_RESPOND)), db: Session = Depends(get_db)):
    if ctx.user_category not in {EFM_USER, DEPARTMENT_USER}:
        raise HTTPException(403, "A valid organizational user category is required.")
    return service.start_work(db, request_id, ctx.user.id, ctx.permissions, ctx.user_category)


@router.post("/{request_id}/responses", response_model=CoordinationRequestOut)
def respond(request_id: uuid.UUID, body: CoordinationResponseCreate,
            ctx: AuthContext = Depends(require_permission(COORDINATION_RESPOND)), db: Session = Depends(get_db)):
    if ctx.user_category not in {EFM_USER, DEPARTMENT_USER}:
        raise HTTPException(403, "A valid organizational user category is required.")
    return service.submit_response(db, request_id, body.response, ctx.user.id, ctx.permissions, ctx.user_category)


@router.post("/{request_id}/review", response_model=CoordinationRequestOut)
def review(request_id: uuid.UUID, body: CoordinationReviewCreate,
           ctx: AuthContext = Depends(require_permission(COORDINATION_REVIEW)), db: Session = Depends(get_db)):
    if ctx.user_category != EFM_USER:
        raise HTTPException(403, "Only EFM Users can review departmental responses.")
    return service.review_response(db, request_id, body.decision, body.reason, ctx.user.id, ctx.permissions)


@router.post("/{request_id}/close", response_model=CoordinationRequestOut)
def close(request_id: uuid.UUID, body: CoordinationAction,
          ctx: AuthContext = Depends(require_permission(COORDINATION_CLOSE)), db: Session = Depends(get_db)):
    if ctx.user_category != EFM_USER:
        raise HTTPException(403, "Only EFM Users can close requests.")
    return service.close_request(db, request_id, body.reason, ctx.user.id, ctx.permissions)


@router.post("/{request_id}/reopen", response_model=CoordinationRequestOut)
def reopen(request_id: uuid.UUID, body: CoordinationAction,
            ctx: AuthContext = Depends(require_permission(COORDINATION_CLOSE)), db: Session = Depends(get_db)):
    if ctx.user_category != EFM_USER:
        raise HTTPException(403, "Only EFM Users can reopen requests.")
    return service.reopen_request(db, request_id, body.reason, ctx.user.id, ctx.permissions)


@router.post("/{request_id}/escalation-draft")
def escalation_draft(request_id: uuid.UUID,
        ctx: AuthContext = Depends(require_permission(COORDINATION_ASSIGN)), db: Session = Depends(get_db)):
    if ctx.user_category != EFM_USER:
        raise HTTPException(403, "Only EFM Users can prepare request escalation drafts.")
    return service.escalation_draft(db, request_id, ctx.user.id, ctx.permissions)
