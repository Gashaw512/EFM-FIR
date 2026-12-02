import uuid
import json
import hmac
import hashlib
import re
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse, Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, require_any_permission, require_permission
from app.core.permissions import (
    ENTITY_VIEW,
    ENTITY_SENSITIVE_VIEW,
    INCIDENT_CREATE,
    INCIDENT_EDIT,
    INCIDENT_EVIDENCE_UPLOAD,
    INCIDENT_EVIDENCE_VIEW,
    INCIDENT_OVERSIGHT_VIEW,
    INCIDENT_REVIEW,
    INCIDENT_VIEW,
    INDICATOR_REVEAL,
    INDICATOR_SEARCH,
    VICTIM_SEARCH,
    VICTIM_SENSITIVE_VIEW,
    VICTIM_VIEW,
)
from app.db.session import get_db
from app.models import FinancialImpact, Incident, IncidentImportDraft, IncidentStatusHistory
from app.schemas.incident_import import IncidentImportPreview, IncidentImportResult
from app.schemas.incident import (
    IncidentConfirmationChange,
    IncidentCreate,
    IncidentDetail,
    IncidentPage,
    IncidentStatusChange,
    IncidentUpdate,
)
from app.services import incidents as svc
from app.services.audit import record_audit
from app.services.incident_import import ImportFileError, MAX_FILE_BYTES, analyze_import
from app.schemas.evidence import EvidenceRecord
from app.services import evidence as evidence_svc
from app.services.evidence import EvidenceError
from app.core.config import get_settings

router = APIRouter(prefix="/incidents", tags=["incidents"])
_READ = require_any_permission(INCIDENT_VIEW, INCIDENT_OVERSIGHT_VIEW)


def _import_draft_record(row: IncidentImportDraft) -> dict:
    return {"id": str(row.id), "filename": row.filename, "content_sha256": row.content_sha256,
            "state": row.state, "created_at": row.created_at, "updated_at": row.updated_at}


def _import_reference(db: Session, row: dict) -> tuple[str, bool]:
    requested = row["incident_ref"]
    if requested and db.scalar(select(Incident.id).where(Incident.incident_ref == requested)) is not None:
        return svc._allocate_reference(db, row["category"].id), True
    return requested or svc._allocate_reference(db, row["category"].id), False


@router.get("/import/drafts")
def list_import_drafts(ctx: AuthContext = Depends(require_permission(INCIDENT_CREATE)), db: Session = Depends(get_db)):
    rows = db.scalars(select(IncidentImportDraft).where(IncidentImportDraft.owner_id == ctx.user.id)
                      .order_by(IncidentImportDraft.updated_at.desc()).limit(20)).all()
    return [_import_draft_record(row) for row in rows]


@router.post("/import/drafts", status_code=status.HTTP_201_CREATED)
async def save_import_draft(
    file: UploadFile | None = File(default=None),
    draft_id: uuid.UUID | None = Form(default=None),
    state: str = Form(default="{}", max_length=100000),
    ctx: AuthContext = Depends(require_permission(INCIDENT_CREATE)), db: Session = Depends(get_db),
):
    try:
        draft_state = json.loads(state)
        if not isinstance(draft_state, dict):
            raise ValueError
    except (TypeError, ValueError, json.JSONDecodeError):
        raise HTTPException(422, "Import draft settings are invalid.") from None
    row = db.get(IncidentImportDraft, draft_id) if draft_id else None
    if draft_id and (row is None or row.owner_id != ctx.user.id):
        raise HTTPException(404, "Import draft not found.")
    if file is not None:
        filename = (file.filename or "").replace("\\", "/").rsplit("/", 1)[-1].strip()
        if not filename or len(filename) > 255 or not filename.lower().endswith((".csv", ".xlsx")):
            raise HTTPException(422, "Choose an .xlsx or .csv file to save this draft.")
        content = await file.read(MAX_FILE_BYTES + 1)
        if len(content) > MAX_FILE_BYTES:
            raise HTTPException(413, "The workbook exceeds the 10 MB import limit.")
        if not content:
            raise HTTPException(422, "The selected workbook is empty.")
        digest = hashlib.sha256(content).hexdigest()
        if row is None:
            count = db.scalar(select(func.count()).select_from(IncidentImportDraft).where(IncidentImportDraft.owner_id == ctx.user.id)) or 0
            if count >= 20:
                raise HTTPException(409, "You have 20 saved import drafts. Delete one before saving another.")
            row = IncidentImportDraft(owner_id=ctx.user.id, filename=filename, content_sha256=digest, content=content, state=draft_state)
            db.add(row)
        else:
            row.filename, row.content_sha256, row.content = filename, digest, content
            row.state = draft_state
    elif row is not None:
        row.state = draft_state
    else:
        raise HTTPException(422, "Choose a workbook before saving an import draft.")
    db.commit()
    db.refresh(row)
    return _import_draft_record(row)


@router.get("/import/drafts/{draft_id}")
def get_import_draft(draft_id: uuid.UUID, ctx: AuthContext = Depends(require_permission(INCIDENT_CREATE)), db: Session = Depends(get_db)):
    row = db.get(IncidentImportDraft, draft_id)
    if row is None or row.owner_id != ctx.user.id:
        raise HTTPException(404, "Import draft not found.")
    return _import_draft_record(row)


@router.get("/import/drafts/{draft_id}/file")
def get_import_draft_file(draft_id: uuid.UUID, ctx: AuthContext = Depends(require_permission(INCIDENT_CREATE)), db: Session = Depends(get_db)):
    row = db.get(IncidentImportDraft, draft_id)
    if row is None or row.owner_id != ctx.user.id:
        raise HTTPException(404, "Import draft not found.")
    media_type = "text/csv" if row.filename.lower().endswith(".csv") else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", row.filename) or "incident-import.xlsx"
    return Response(row.content, media_type=media_type,
                    headers={"Content-Disposition": f'attachment; filename="{safe_name}"', "Cache-Control": "no-store"})


@router.delete("/import/drafts/{draft_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_import_draft(draft_id: uuid.UUID, ctx: AuthContext = Depends(require_permission(INCIDENT_CREATE)), db: Session = Depends(get_db)):
    row = db.get(IncidentImportDraft, draft_id)
    if row is None or row.owner_id != ctx.user.id:
        raise HTTPException(404, "Import draft not found.")
    db.delete(row)
    db.commit()


def _evidence_incident(db: Session, incident_id: uuid.UUID) -> Incident:
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise HTTPException(404, "Incident not found")
    return incident


def _raise_evidence_error(exc: EvidenceError) -> None:
    raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None


@router.get("/evidence-upload-policy")
def evidence_upload_policy(_: AuthContext = Depends(require_permission(INCIDENT_EVIDENCE_UPLOAD))):
    settings = get_settings()
    return {"max_upload_bytes": settings.evidence_max_upload_bytes,
            "allowed_extensions": [".pdf", ".docx", ".jpg", ".jpeg", ".png", ".webp", ".txt", ".csv", ".xlsx"]}


@router.post("", response_model=IncidentDetail, status_code=status.HTTP_201_CREATED)
def create(
    body: IncidentCreate,
    ctx: AuthContext = Depends(require_permission(INCIDENT_CREATE)),
    db: Session = Depends(get_db),
) -> IncidentDetail:
    return svc.create_incident(db, body, ctx.user.id)


@router.get("", response_model=IncidentPage)
def list_incidents(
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
    incomplete_imports: bool = False,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    sort_by: Literal["date_detected", "incident_ref", "severity", "financial_loss", "status", "created_at"] = "date_detected",
    sort_order: Literal["asc", "desc"] = "desc",
    _: AuthContext = Depends(_READ),
    db: Session = Depends(get_db),
) -> IncidentPage:
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "date_from must not be after date_to")
    if branch_id and branch_unassigned:
        raise HTTPException(422, "Choose a specific responsible branch or records without a branch")
    return svc.list_incidents(
        db,
        search=search,
        date_from=date_from,
        date_to=date_to,
        category_id=category_id,
        type_id=type_id,
        severity=severity,
        status_id=status_id,
        channel=channel,
        currency=currency,
        branch_id=branch_id,
        branch_unassigned=branch_unassigned,
        incomplete_imports=incomplete_imports,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        sort_order=sort_order,
    )


def _parse_column_mapping(raw_mapping: str | None) -> dict[int, str | None] | None:
    if not raw_mapping:
        return None
    try:
        raw = json.loads(raw_mapping)
        if not isinstance(raw, dict):
            raise ValueError
        return {int(index): (str(field) if field else None) for index, field in raw.items()}
    except (ValueError, TypeError, json.JSONDecodeError):
        raise HTTPException(422, "Column mapping must be a valid JSON object of column indexes and EFM-FIR fields.") from None


def _parse_row_corrections(raw_corrections: str | None) -> dict[int, dict[str, str | None]] | None:
    if not raw_corrections:
        return None
    try:
        raw = json.loads(raw_corrections)
        if not isinstance(raw, dict) or len(raw) > 5000:
            raise ValueError
        parsed: dict[int, dict[str, str | None]] = {}
        for row, corrections in raw.items():
            row_number = int(row)
            if str(row_number) != str(row) or not isinstance(corrections, dict):
                raise ValueError
            parsed[row_number] = corrections
        return parsed
    except (ValueError, TypeError, json.JSONDecodeError):
        raise HTTPException(422, "Row corrections must be a valid JSON object keyed by source row number.") from None


async def _analyze_upload(
    db: Session,
    file: UploadFile,
    currency_override: str | None,
    column_mapping_raw: str | None = None,
    date_format: str | None = None,
    reference_mappings_raw: str | None = None,
    row_corrections_raw: str | None = None,
):
    content = await file.read(MAX_FILE_BYTES + 1)
    try:
        reference_mappings = None
        if reference_mappings_raw:
            try:
                reference_mappings = json.loads(reference_mappings_raw)
                if not isinstance(reference_mappings, dict):
                    raise ValueError
            except (ValueError, TypeError, json.JSONDecodeError):
                raise HTTPException(422, "Reference mappings must be a valid JSON object.") from None
        return analyze_import(db, file.filename or "", content, currency_override,
                              _parse_column_mapping(column_mapping_raw), date_format, reference_mappings,
                              _parse_row_corrections(row_corrections_raw))
    except ImportFileError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/import/preview", response_model=IncidentImportPreview)
async def preview_import(
    file: UploadFile = File(...),
    currency_override: str | None = Form(default=None, max_length=3),
    column_mapping: str | None = Form(default=None, max_length=10000),
    date_format: str | None = Form(default=None, max_length=3),
    reference_mappings: str | None = Form(default=None, max_length=50000),
    row_corrections: str | None = Form(default=None, max_length=100000),
    ctx: AuthContext = Depends(require_permission(INCIDENT_CREATE)),
    db: Session = Depends(get_db),
) -> IncidentImportPreview:
    _ = ctx  # Permission check is required even though preview does not create records.
    analysis = await _analyze_upload(db, file, currency_override, column_mapping, date_format, reference_mappings, row_corrections)
    return analysis.preview


@router.post("/import", response_model=IncidentImportResult, status_code=status.HTTP_201_CREATED)
async def import_historical_incidents(
    file: UploadFile = File(...),
    currency_override: str | None = Form(default=None, max_length=3),
    accept_ignored_columns: bool = Form(default=False),
    column_mapping: str | None = Form(default=None, max_length=10000),
    date_format: str | None = Form(default=None, max_length=3),
    reference_mappings: str | None = Form(default=None, max_length=50000),
    row_corrections: str | None = Form(default=None, max_length=100000),
    draft_id: uuid.UUID | None = Form(default=None),
    preview_fingerprint: str | None = Form(default=None, min_length=64, max_length=64),
    ctx: AuthContext = Depends(require_permission(INCIDENT_CREATE)),
    db: Session = Depends(get_db),
) -> IncidentImportResult:
    draft = db.get(IncidentImportDraft, draft_id) if draft_id else None
    if draft_id and (draft is None or draft.owner_id != ctx.user.id):
        raise HTTPException(404, "Import draft not found.")
    analysis = await _analyze_upload(db, file, currency_override, column_mapping, date_format, reference_mappings, row_corrections)
    preview = analysis.preview
    if preview_fingerprint is None:
        raise HTTPException(422, "Preview this workbook and mapping before importing.")
    if not hmac.compare_digest(preview_fingerprint, preview.preview_fingerprint):
        raise HTTPException(409, "The workbook, mapping, or reference validation changed after preview. Preview it again before importing.")
    if preview.ignored_columns and not accept_ignored_columns:
        raise HTTPException(422, "The workbook contains extra columns. Confirm in the preview that they may be ignored.")

    import_id = uuid.uuid4()
    imported_ids: list[str] = []
    complete_count = 0
    incomplete_count = 0
    preview_by_row = {item.row: item for item in analysis.row_results}
    try:
        for row in analysis.importable_rows:
            source_incident_ref = row["source_incident_ref"]
            incident_ref, collision_assigned = _import_reference(db, row)
            workflow_status = row["status"] if row["outcome"] == "complete" else None
            incident = Incident(
                incident_ref=incident_ref,
                registration_request_id=row["row_key"],
                registration_payload_hash=row["content_hash"],
                incident_date=row["date_detected"],
                date_detected=row["date_detected"],
                fraud_type_id=row["category"].id if row["category"] else None,
                fraud_subtype_id=row["subtype"].id if row["subtype"] else None,
                status_id=workflow_status.id if workflow_status else None,
                branch_id=row["branch"].id if row["branch"] else None,
                external_reference=row["external_reference"],
                reporting_officer=row["historical_registrar"],
                brief_description=row["brief_description"],
                severity=row["severity"],
                control_gap_identified=row["control_gap"],
                fraud_channel=row["channel"],
                registered_by_id=ctx.user.id,
                last_updated_by_id=ctx.user.id,
                is_confirmed_fraud=False,
            )
            try:
                with db.begin_nested():
                    db.add(incident)
                    db.flush()
            except IntegrityError as exc:
                constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", "") or ""
                if not row["incident_ref"] or (constraint and "incident_ref" not in constraint):
                    raise
                incident_ref = svc._allocate_reference(db, row["category"].id)
                collision_assigned = True
                incident.incident_ref = incident_ref
                with db.begin_nested():
                    db.add(incident)
                    db.flush()
            if any(row[key] is not None for key in ("currency", "financial_loss", "amount_recovered")):
                db.add(FinancialImpact(
                    incident_id=incident.id, currency=row["currency"],
                    actual_loss=row["financial_loss"], recovered_amount=row["amount_recovered"],
                ))
            if workflow_status:
                db.add(IncidentStatusHistory(
                    incident_id=incident.id, from_status_id=None, to_status_id=workflow_status.id,
                    changed_by_id=ctx.user.id,
                    reason="Historical status imported from Excel; source incident ID preserved",
                ))
            record_audit(
                db, user_id=ctx.user.id, action="INCIDENT_IMPORTED",
                record_type="incident", record_ref=incident.incident_ref,
                new_value={
                    "source": "historical_excel_import", "batch_id": str(import_id),
                    "source_incident_id": source_incident_ref,
                    "system_id_assigned_due_to_collision": collision_assigned,
                    "source_row": row["source_row"], "source_file_sha256": row["content_hash"],
                    "source_fields": row["source_fields"],
                    "missing_fields": row["missing_fields"],
                    "source_status": row["source_reference_values"].get("status"),
                    "source_reference_values": row["source_reference_values"],
                    "source_detection_date": row["source_detection_date"],
                    "source_currency": row["source_currency"],
                    "currency_applied": row["currency"],
                    "source_net_loss": format(row["source_net_loss"], ".2f") if row["source_net_loss"] is not None else None,
                    "calculated_net_loss": format(row["net_loss"], ".2f") if row["net_loss"] is not None else None,
                    "net_loss_difference": format(row["net_loss_difference"], ".2f") if row["net_loss_difference"] is not None else None,
                    "reference_mapping_decisions": {
                        "category_id": str(row["category"].id) if row["category"] else None,
                        "fraud_type_id": str(row["subtype"].id) if row["subtype"] else None,
                        "branch_id": str(row["branch"].id) if row["branch"] else None,
                        "status_id": str(row["status"].id) if row["status"] else None,
                    },
                    "row_corrections": row["applied_corrections"],
                    "outcome": row["outcome"],
                },
            )
            imported_ids.append(incident.incident_ref)
            result_row = preview_by_row[row["source_row"]]
            result_row.incident_id = incident.incident_ref
            if collision_assigned:
                result_row.warnings.append(f"Uploaded Incident ID {source_incident_ref} was already registered; the system assigned {incident_ref}. The uploaded ID remains in import history.")
            if result_row.outcome == "incomplete":
                incomplete_count += 1
            else:
                complete_count += 1

        record_audit(
            db, user_id=ctx.user.id, action="INCIDENT_IMPORT_COMPLETED",
            record_type="incident_import", record_ref=str(import_id),
            new_value={
                "imported_count": len(imported_ids), "complete_count": complete_count,
                "incomplete_count": incomplete_count, "rejected_count": preview.rejected_rows,
                "source": "historical_excel_import", "source_file_sha256": analysis.content_hash,
                "source_column_mapping": analysis.source_column_mapping,
                "currency_override": preview.currency_override,
                "date_format": date_format.upper() if date_format else None,
                "reference_mappings": json.loads(reference_mappings) if reference_mappings else {},
                "corrected_row_count": sum(1 for row in analysis.importable_rows if row["applied_corrections"]),
            },
        )
        if draft is not None:
            db.delete(draft)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "The import could not be completed because a record changed during saving. Your saved import draft is still available; reopen it and review the affected rows.") from exc
    except Exception:
        db.rollback()
        raise

    for row_result in analysis.row_results:
        row_result.source_values = {}
    return IncidentImportResult(
        imported_count=len(imported_ids), complete_count=complete_count,
        incomplete_count=incomplete_count, rejected_count=preview.rejected_rows,
        incident_ids=imported_ids, rows=analysis.row_results,
    )


@router.get("/{incident_id}", response_model=IncidentDetail)
def detail(
    incident_id: uuid.UUID,
    ctx: AuthContext = Depends(_READ),
    db: Session = Depends(get_db),
) -> IncidentDetail:
    result = svc.get_incident(
        db,
        incident_id,
        oversight=INCIDENT_VIEW not in ctx.permissions,
        include_entities=ENTITY_VIEW in ctx.permissions,
        reveal_entities=ENTITY_SENSITIVE_VIEW in ctx.permissions,
        include_indicators=INDICATOR_SEARCH in ctx.permissions,
        reveal_indicators=INDICATOR_REVEAL in ctx.permissions,
        include_victims=bool(ctx.permissions.intersection({VICTIM_VIEW, VICTIM_SEARCH})),
        reveal_victims=VICTIM_SENSITIVE_VIEW in ctx.permissions,
    )
    if INDICATOR_REVEAL in ctx.permissions and result.associated_indicators:
        record_audit(db, user_id=ctx.user.id, action="INCIDENT_INDICATORS_VIEWED", record_type="incident",
                     record_ref=result.incident_ref, details=f"revealed_indicators={len(result.associated_indicators)}")
        db.commit()
    if VICTIM_SENSITIVE_VIEW in ctx.permissions and result.associated_victims:
        for victim in result.associated_victims:
            record_audit(
                db, user_id=ctx.user.id, action="VICTIM_SENSITIVE_VIEWED",
                record_type="victim", record_ref=victim.victim_ref,
                details=f"Sensitive victim fields viewed through incident {result.incident_ref}",
            )
        db.commit()
    viewed_entities = [item for item in result.associated_entities if item.full_name is not None]
    if viewed_entities:
        for entity in viewed_entities:
            record_audit(
                db,
                user_id=ctx.user.id,
                action="ENTITY_SENSITIVE_VIEWED",
                record_type="entity",
                record_ref=entity.entity_ref,
                details=f"Sensitive profile name viewed through incident {result.incident_ref}",
            )
        db.commit()
    return result


@router.get("/{incident_id}/evidence", response_model=list[EvidenceRecord])
def list_evidence(
    incident_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permission(INCIDENT_EVIDENCE_VIEW)),
    db: Session = Depends(get_db),
):
    if INCIDENT_VIEW not in ctx.permissions:
        raise HTTPException(403, "You do not have permission to view this incident's evidence")
    incident = _evidence_incident(db, incident_id)
    items = evidence_svc.list_incident_evidence(db, incident, ctx.user.id)
    record_audit(db, user_id=ctx.user.id, action="INCIDENT_EVIDENCE_LIST_VIEWED", record_type="incident",
                 record_ref=incident.incident_ref, new_value={"evidence_count": len(items)})
    db.commit()
    return items


@router.post("/{incident_id}/evidence", response_model=EvidenceRecord, status_code=status.HTTP_201_CREATED)
async def upload_evidence(
    incident_id: uuid.UUID,
    file: UploadFile = File(...),
    ctx: AuthContext = Depends(require_permission(INCIDENT_EVIDENCE_UPLOAD)),
    db: Session = Depends(get_db),
):
    if INCIDENT_EDIT not in ctx.permissions or INCIDENT_EVIDENCE_VIEW not in ctx.permissions:
        raise HTTPException(403, "You do not have permission to add evidence to this incident")
    incident = _evidence_incident(db, incident_id)
    limit = get_settings().evidence_max_upload_bytes
    content = await file.read(limit + 1)
    await file.close()
    try:
        return evidence_svc.upload_incident_evidence(db, incident, ctx.user.id, file.filename or "", content)
    except EvidenceError as exc:
        _raise_evidence_error(exc)


@router.get("/{incident_id}/evidence/{evidence_ref}", response_model=EvidenceRecord)
def evidence_metadata(
    incident_id: uuid.UUID,
    evidence_ref: str,
    ctx: AuthContext = Depends(require_permission(INCIDENT_EVIDENCE_VIEW)),
    db: Session = Depends(get_db),
):
    if INCIDENT_VIEW not in ctx.permissions:
        raise HTTPException(403, "You do not have permission to view this incident's evidence")
    incident = _evidence_incident(db, incident_id)
    try:
        item, metadata = evidence_svc.get_incident_evidence(db, incident, evidence_ref)
        record_audit(db, user_id=ctx.user.id, action="INCIDENT_EVIDENCE_METADATA_VIEWED", record_type="incident_evidence",
                     record_ref=item.evidence_ref, new_value={"incident_reference": incident.incident_ref,
                                                               "outcome": item.scan_status})
        db.commit()
        return metadata
    except EvidenceError as exc:
        _raise_evidence_error(exc)


@router.post("/{incident_id}/evidence/{evidence_ref}/scan", response_model=EvidenceRecord)
def rescan_evidence(
    incident_id: uuid.UUID,
    evidence_ref: str,
    ctx: AuthContext = Depends(require_permission(INCIDENT_EVIDENCE_UPLOAD)),
    db: Session = Depends(get_db),
):
    if INCIDENT_EDIT not in ctx.permissions or INCIDENT_EVIDENCE_VIEW not in ctx.permissions:
        raise HTTPException(403, "You do not have permission to rescan evidence for this incident")
    incident = _evidence_incident(db, incident_id)
    try:
        return evidence_svc.rescan_incident_evidence(db, incident, evidence_ref, ctx.user.id)
    except EvidenceError as exc:
        _raise_evidence_error(exc)


@router.get("/{incident_id}/evidence/{evidence_ref}/download")
def download_evidence(
    incident_id: uuid.UUID,
    evidence_ref: str,
    ctx: AuthContext = Depends(require_permission(INCIDENT_EVIDENCE_VIEW)),
    db: Session = Depends(get_db),
):
    if INCIDENT_VIEW not in ctx.permissions:
        raise HTTPException(403, "You do not have permission to view this incident's evidence")
    incident = _evidence_incident(db, incident_id)
    try:
        item, path, _metadata = evidence_svc.authorize_download(db, incident, evidence_ref, ctx.user.id)
    except EvidenceError as exc:
        _raise_evidence_error(exc)
    return FileResponse(path, media_type=item.detected_media_type, filename=item.original_filename,
                        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"})


@router.patch("/{incident_id}", response_model=IncidentDetail)
def update(
    incident_id: uuid.UUID,
    body: IncidentUpdate,
    ctx: AuthContext = Depends(require_permission(INCIDENT_EDIT)),
    db: Session = Depends(get_db),
) -> IncidentDetail:
    return svc.update_incident(db, incident_id, body, ctx.user.id)


@router.post("/{incident_id}/submit", response_model=IncidentDetail)
def submit(
    incident_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permission(INCIDENT_CREATE)),
    db: Session = Depends(get_db),
) -> IncidentDetail:
    return svc.submit_incident(db, incident_id, ctx.user.id)


@router.post("/{incident_id}/status", response_model=IncidentDetail)
def change_status(
    incident_id: uuid.UUID,
    body: IncidentStatusChange,
    ctx: AuthContext = Depends(require_permission(INCIDENT_REVIEW)),
    db: Session = Depends(get_db),
) -> IncidentDetail:
    return svc.change_status(db, incident_id, body, ctx.user.id)


@router.post("/{incident_id}/confirmation", response_model=IncidentDetail)
def change_confirmation(
    incident_id: uuid.UUID,
    body: IncidentConfirmationChange,
    ctx: AuthContext = Depends(require_permission(INCIDENT_REVIEW)),
    db: Session = Depends(get_db),
) -> IncidentDetail:
    return svc.change_confirmation(db, incident_id, body, ctx.user.id)
