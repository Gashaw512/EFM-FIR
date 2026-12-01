from datetime import date

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session
import uuid

from app.api.deps import AuthContext, require_permission, require_any_permission
from app.core.permissions import (
    COORDINATION_ASSIGN, COORDINATION_CLOSE, COORDINATION_CREATE, COORDINATION_RESPOND,
    COORDINATION_REVIEW, COORDINATION_VIEW, DEPARTMENT_USER, EFM_USER, INCIDENT_EVIDENCE_UPLOAD,
)
from app.core.config import get_settings
from app.db.session import get_db
from app.models import AppUser, CoordinationAttachment, CoordinationRequest, CoordinationResponse, EvidenceObject
from app.schemas.coordination import (
    CoordinationAction, CoordinationAssignmentChange, CoordinationAttachmentOut, CoordinationCreate,
    CoordinationDepartmentOut, CoordinationMemberOut, CoordinationRequestOut,
    CoordinationRequestPageOut, CoordinationSummaryOut,
    CoordinationRequestUpdate, CoordinationResponseCreate, CoordinationReviewCreate,
)
from app.services import coordination as service
from app.services import evidence as evidence_service
from app.services.evidence import EvidenceError
from app.services.audit import record_audit

router = APIRouter(prefix="/coordination/requests", tags=["coordination"])


def _request_for_attachment(db: Session, request_id, ctx: AuthContext) -> CoordinationRequest:
    # This performs the same user-category, current-membership and request-scope check as detail.
    service.request_detail(db, request_id, ctx.user.id, ctx.permissions, user_category=ctx.user_category)
    request = db.get(CoordinationRequest, request_id)
    if request is None:
        raise HTTPException(404, "Coordination request not found")
    return request


def _response_attachment_allowed(db: Session, request: CoordinationRequest, response_id, ctx: AuthContext) -> CoordinationResponse:
    service.request_detail(db, request.id, ctx.user.id, ctx.permissions, user_category=ctx.user_category)
    if ctx.user_category != DEPARTMENT_USER:
        raise HTTPException(403, "Only an authorized member of the assigned department can attach response files.")
    response = db.scalar(select(CoordinationResponse).where(
        CoordinationResponse.id == response_id,
        CoordinationResponse.request_id == request.id,
    ))
    current = service._current_assignment(db, request.id)
    if (response is None or current is None or response.assignment_id != current.id or
        not service._assignee_or_member(db, current, ctx.user.id, service.business_today())):
        raise HTTPException(404, "Response was not found in the current department assignment.")
    return response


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
        due_through: date | None = None,
        incident_id: uuid.UUID | None = None, page: int = Query(default=1, ge=1), page_size: int = Query(default=20, ge=1, le=100),
        ctx: AuthContext = Depends(require_permission(COORDINATION_VIEW)), db: Session = Depends(get_db)):
    if ctx.user_category not in {EFM_USER, DEPARTMENT_USER}:
        raise HTTPException(403, "A valid organizational user category is required.")
    allowed = {"Submitted", "Assigned", "In Progress", "Response Submitted", "Clarification Requested", "Reviewed", "Closed", "Reopened", "Withdrawn"}
    if status and status not in allowed:
        raise HTTPException(422, "Unknown coordination request status.")
    return service.list_requests(db, ctx.user.id, ctx.permissions, status=status,
        overdue_only=overdue_only, due_through=due_through, page=page, page_size=page_size, incident_id=incident_id,
        user_category=ctx.user_category)


@router.get("/summary", response_model=CoordinationSummaryOut)
def coordination_summary(start_date: date | None = None, end_date: date | None = None,
        ctx: AuthContext = Depends(require_permission(COORDINATION_VIEW)), db: Session = Depends(get_db)):
    if ctx.user_category not in {EFM_USER, DEPARTMENT_USER}:
        raise HTTPException(403, "A valid organizational user category is required.")
    if start_date and end_date and start_date > end_date:
        raise HTTPException(422, "start_date must not be after end_date")
    return service.coordination_summary(db, ctx.user.id, ctx.permissions,
        user_category=ctx.user_category, start_date=start_date, end_date=end_date)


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


@router.patch("/{request_id}", response_model=CoordinationRequestOut)
def amend_request(request_id: uuid.UUID, body: CoordinationRequestUpdate,
        ctx: AuthContext = Depends(require_permission(COORDINATION_CREATE)), db: Session = Depends(get_db)):
    if ctx.user_category != EFM_USER:
        raise HTTPException(403, "Only EFM Users can edit a departmental request.")
    return service.amend_request(db, request_id, body, ctx.user.id, ctx.permissions, user_category=ctx.user_category)


@router.post("/{request_id}/withdraw", response_model=CoordinationRequestOut)
def withdraw_request(request_id: uuid.UUID, body: CoordinationAction,
        ctx: AuthContext = Depends(require_permission(COORDINATION_CLOSE)), db: Session = Depends(get_db)):
    if ctx.user_category != EFM_USER:
        raise HTTPException(403, "Only EFM Users can withdraw a departmental request.")
    return service.withdraw_request(db, request_id, body.reason, ctx.user.id, ctx.permissions, user_category=ctx.user_category)


@router.post("/{request_id}/attachments", response_model=CoordinationAttachmentOut, status_code=201)
async def upload_request_attachment(request_id: uuid.UUID, file: UploadFile = File(...),
        ctx: AuthContext = Depends(require_permission(COORDINATION_CREATE)), db: Session = Depends(get_db)):
    request = _request_for_attachment(db, request_id, ctx)
    if ctx.user_category != EFM_USER or COORDINATION_CREATE not in ctx.permissions:
        raise HTTPException(403, "Only an authorized EFM requester can attach files to the request.")
    if request.requested_by_id != ctx.user.id and COORDINATION_VIEW_ALL not in ctx.permissions:
        raise HTTPException(403, "Only the requester or an authorized oversight user can attach request files.")
    if request.status == "Closed" or db.scalar(select(CoordinationResponse.id).where(CoordinationResponse.request_id == request.id)):
        raise HTTPException(409, "Request files cannot be added after a response or closure; use the request history.")
    limit = get_settings().evidence_max_upload_bytes
    content = await file.read(limit + 1)
    await file.close()
    try:
        return evidence_service.upload_coordination_attachment(db, request, None, ctx.user.id, file.filename or "", content)
    except EvidenceError as exc:
        raise HTTPException(exc.status_code, exc.detail) from None


@router.post("/{request_id}/responses/{response_id}/attachments", response_model=CoordinationAttachmentOut, status_code=201)
async def upload_response_attachment(request_id: uuid.UUID, response_id: uuid.UUID,
        file: UploadFile = File(...), ctx: AuthContext = Depends(require_permission(COORDINATION_RESPOND)),
        db: Session = Depends(get_db)):
    request = _request_for_attachment(db, request_id, ctx)
    _response_attachment_allowed(db, request, response_id, ctx)
    limit = get_settings().evidence_max_upload_bytes
    content = await file.read(limit + 1)
    await file.close()
    try:
        return evidence_service.upload_coordination_attachment(db, request, response_id, ctx.user.id, file.filename or "", content)
    except EvidenceError as exc:
        raise HTTPException(exc.status_code, exc.detail) from None


@router.get("/{request_id}/attachments/{attachment_id}/download")
def download_coordination_attachment(request_id: uuid.UUID, attachment_id: uuid.UUID,
        ctx: AuthContext = Depends(require_permission(COORDINATION_VIEW)), db: Session = Depends(get_db)):
    request = _request_for_attachment(db, request_id, ctx)
    try:
        link, item, _metadata = evidence_service.get_coordination_attachment(db, request.id, attachment_id)
        detail = service.request_detail(db, request.id, ctx.user.id, ctx.permissions, user_category=ctx.user_category)
        if ctx.user_category == DEPARTMENT_USER and link.response_id is not None and all(
            response["id"] != link.response_id for response in detail["responses"]
        ):
            raise HTTPException(404, "Attachment was not found for this request.")
        path = evidence_service.authorize_coordination_download(db, link, item, ctx.user.id, request.request_ref)
    except EvidenceError as exc:
        raise HTTPException(exc.status_code, exc.detail) from None
    return FileResponse(path, media_type=item.detected_media_type, filename=item.original_filename,
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"})


@router.post("/{request_id}/attachments/{attachment_id}/scan")
def rescan_coordination_attachment(request_id: uuid.UUID, attachment_id: uuid.UUID,
        ctx: AuthContext = Depends(require_permission(INCIDENT_EVIDENCE_UPLOAD)), db: Session = Depends(get_db)):
    request = _request_for_attachment(db, request_id, ctx)
    link, item, _metadata = evidence_service.get_coordination_attachment(db, request.id, attachment_id)
    if ctx.user_category != EFM_USER:
        raise HTTPException(403, "Only authorized EFM Users can request a security rescan.")
    try:
        return evidence_service.rescan_coordination_attachment(db, link, item, ctx.user.id, request.request_ref)
    except EvidenceError as exc:
        raise HTTPException(exc.status_code, exc.detail) from None


@router.post("/{request_id}/attachments/{attachment_id}/withdraw")
def withdraw_coordination_attachment(request_id: uuid.UUID, attachment_id: uuid.UUID,
        body: CoordinationAction, ctx: AuthContext = Depends(require_any_permission(COORDINATION_VIEW, COORDINATION_CREATE)),
        db: Session = Depends(get_db)):
    request = _request_for_attachment(db, request_id, ctx)
    link = db.scalar(select(CoordinationAttachment).where(CoordinationAttachment.id == attachment_id,
        CoordinationAttachment.request_id == request.id, CoordinationAttachment.withdrawn_at.is_(None)))
    if link is None:
        raise HTTPException(404, "Attachment was not found for this request.")
    if ctx.user_category == EFM_USER:
        if link.response_id is not None or COORDINATION_CREATE not in ctx.permissions or (request.requested_by_id != ctx.user.id and COORDINATION_VIEW_ALL not in ctx.permissions):
            raise HTTPException(403, "Only the requester or authorized oversight staff can withdraw a request attachment.")
    elif ctx.user_category == DEPARTMENT_USER:
        if COORDINATION_RESPOND not in ctx.permissions or link.response_id is None or link.uploaded_by_id != ctx.user.id:
            raise HTTPException(403, "Department Users may withdraw only their own response attachments.")
        _response_attachment_allowed(db, request, link.response_id, ctx)
    else:
        raise HTTPException(403, "A valid organizational user category is required.")
    from datetime import UTC, datetime
    link.withdrawn_at, link.withdrawn_by_id, link.withdrawal_reason = datetime.now(UTC), ctx.user.id, body.reason
    record_audit(db, user_id=ctx.user.id, action="COORDINATION_ATTACHMENT_WITHDRAWN", record_type="coordination_request",
        record_ref=request.request_ref, new_value={"attachment_id": str(link.id)}, details=body.reason)
    db.commit()
    return {"withdrawn": True}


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
