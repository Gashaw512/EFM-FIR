"""Private incident evidence storage and scan boundary.

Files remain in a non-public quarantine directory. Only the scanner's explicit
clean result transitions an object to downloadable. This module never accepts
storage paths or scanner commands from a request.
"""
from __future__ import annotations

from datetime import UTC, datetime
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import os
import re
import stat
import subprocess
from uuid import uuid4
import zipfile

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models import AppUser, EvidenceObject, Incident, IncidentEvidence, CoordinationAttachment, CoordinationRequest
from app.services.audit import record_audit

MAX_FILENAME_LENGTH = 255
SCAN_TIMEOUT_SECONDS = 30
_ALLOWED = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".txt": "text/plain",
    ".csv": "text/csv",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


class EvidenceError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


def safe_filename(value: str | None) -> str:
    if not value or any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise EvidenceError(422, "Provide a valid evidence filename.")
    # Client filenames are labels only. Normalize both Windows and POSIX path separators;
    # never use this value when constructing a storage path.
    name = value.replace("\\", "/").rsplit("/", 1)[-1].strip()
    if not name or len(name) > MAX_FILENAME_LENGTH or name in {".", ".."}:
        raise EvidenceError(422, "Evidence filename is empty or too long.")
    suffix = Path(name).suffix.casefold()
    if suffix not in _ALLOWED:
        raise EvidenceError(422, "Allowed evidence types are PDF, PNG, JPEG, WebP, TXT, CSV, XLSX, and DOCX.")
    return name


def detect_media_type(filename: str, content: bytes) -> str:
    """Detect supported types from bytes and require the extension to agree."""
    suffix = Path(filename).suffix.casefold()
    expected = _ALLOWED.get(suffix)
    detected: str | None = None
    if content.startswith(b"%PDF-"):
        detected = "application/pdf"
    elif content.startswith(b"\x89PNG\r\n\x1a\n"):
        detected = "image/png"
    elif content.startswith(b"\xff\xd8\xff"):
        detected = "image/jpeg"
    elif len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        detected = "image/webp"
    elif content.startswith(b"PK\x03\x04"):
        detected = _detect_ooxml(content)
    else:
        try:
            decoded = content.decode("utf-8-sig")
            if all(char in "\t\n\r" or ord(char) >= 32 for char in decoded):
                detected = "text/csv" if suffix == ".csv" else "text/plain"
        except UnicodeDecodeError:
            pass
    if detected is None or expected != detected:
        raise EvidenceError(422, "File contents do not match a supported evidence type and filename extension.")
    return detected


def _detect_ooxml(content: bytes) -> str | None:
    try:
        with zipfile.ZipFile(BytesIO(content)) as archive:
            entries = archive.infolist()
            if len(entries) > 1000 or sum(item.file_size for item in entries) > 100_000_000:
                return None
            if any(item.file_size > 0 and item.file_size / max(item.compress_size, 1) > 200 for item in entries):
                return None
            names = {item.filename for item in entries}
            if "[Content_Types].xml" not in names:
                return None
            if "word/document.xml" in names:
                return _ALLOWED[".docx"]
            if "xl/workbook.xml" in names:
                return _ALLOWED[".xlsx"]
    except (OSError, zipfile.BadZipFile, ValueError):
        return None
    return None


def _private_directory(settings: Settings | None = None) -> Path:
    config = settings or get_settings()
    root = config.evidence_storage_path.expanduser().absolute()
    public_root = (Path(__file__).resolve().parents[3] / "frontend" / "public").resolve()
    try:
        if root.resolve(strict=False).is_relative_to(public_root):
            raise EvidenceError(503, "Evidence storage must be outside the public frontend directory.")
    except OSError:
        raise EvidenceError(503, "Private evidence storage is unavailable.") from None
    try:
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
        quarantine = root / "quarantine"
        quarantine.mkdir(mode=0o700, exist_ok=True)
        if root.is_symlink() or quarantine.is_symlink():
            raise EvidenceError(503, "Private evidence storage cannot use symbolic links.")
        if os.name != "nt":
            root.chmod(0o700)
            quarantine.chmod(0o700)
            if stat.S_IMODE(root.stat().st_mode) & 0o077 or stat.S_IMODE(quarantine.stat().st_mode) & 0o077:
                raise EvidenceError(503, "Private evidence directory permissions are too broad.")
        return quarantine.resolve(strict=True)
    except EvidenceError:
        raise
    except OSError:
        raise EvidenceError(503, "Private evidence storage is unavailable.") from None


def _persist_private(quarantine: Path, storage_key: str, content: bytes) -> Path:
    if not re.fullmatch(r"[0-9a-f]{32}\.bin", storage_key):
        raise EvidenceError(500, "Evidence storage identifier is invalid.")
    path = quarantine / storage_key
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        descriptor = os.open(path, flags, 0o600)
        with os.fdopen(descriptor, "wb") as target:
            target.write(content)
            target.flush()
            os.fsync(target.fileno())
        if os.name != "nt":
            path.chmod(0o600)
            if stat.S_IMODE(path.stat().st_mode) & 0o077:
                path.unlink(missing_ok=True)
                raise EvidenceError(503, "Private evidence file permissions are too broad.")
        return path
    except EvidenceError:
        path.unlink(missing_ok=True)
        raise
    except OSError:
        path.unlink(missing_ok=True)
        raise EvidenceError(503, "Evidence could not be written to private storage.") from None


def _stored_path(storage_key: str, settings: Settings | None = None) -> Path:
    directory = _private_directory(settings)
    if not re.fullmatch(r"[0-9a-f]{32}\.bin", storage_key):
        raise EvidenceError(404, "Evidence file is unavailable.")
    path = directory / storage_key
    try:
        if path.is_symlink() or not stat.S_ISREG(path.stat().st_mode) or path.resolve(strict=True).parent != directory:
            raise EvidenceError(404, "Evidence file is unavailable.")
    except OSError:
        raise EvidenceError(404, "Evidence file is unavailable.") from None
    return path


def _scanner(settings: Settings) -> str | None:
    configured = settings.evidence_scanner_path.strip()
    # Do not discover or execute an arbitrary PATH program implicitly. An
    # administrator must explicitly configure the approved ClamAV executable.
    if not configured:
        return None
    executable = Path(configured)
    if not executable.is_absolute() or executable.is_symlink() or not executable.is_file():
        return None
    if os.name != "nt" and not os.access(executable, os.X_OK):
        return None
    return str(executable)


def _scan(path: Path, settings: Settings) -> tuple[str, str | None]:
    executable = _scanner(settings)
    if executable is None:
        return "awaiting_scan", "scanner_unavailable"
    try:
        result = subprocess.run(
            [executable, "--no-summary", "--", str(path)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=SCAN_TIMEOUT_SECONDS, check=False, shell=False,
        )
    except subprocess.TimeoutExpired:
        return "failed", "scanner_timeout"
    except OSError:
        return "failed", "scanner_execution_failed"
    if result.returncode == 0:
        return "clean", None
    if result.returncode == 1:
        return "rejected", "malware_detected"
    return "failed", "scanner_error"


def _audit(db: Session, actor_id, action: str, incident: Incident, evidence: EvidenceObject,
           outcome: str, details: str | None = None) -> None:
    record_audit(
        db, user_id=actor_id, action=action, record_type="incident_evidence", record_ref=evidence.evidence_ref,
        new_value={"incident_reference": incident.incident_ref, "outcome": outcome,
                   "file_size": evidence.file_size, "scan_status": evidence.scan_status},
        details=details,
    )


def _public_record(db: Session, item: EvidenceObject, linked_at: datetime) -> dict:
    uploader = db.get(AppUser, item.uploaded_by_id)
    return {
        "evidence_ref": item.evidence_ref,
        "original_filename": item.original_filename,
        "detected_media_type": item.detected_media_type,
        "file_size": item.file_size,
        "sha256": item.sha256,
        "uploaded_by": uploader.full_name if uploader else "Unavailable",
        "uploaded_at": item.uploaded_at,
        "linked_at": linked_at,
        "scan_status": item.scan_status,
        "lifecycle_status": item.lifecycle_status,
        "scan_message": {
            "awaiting_scan": "File is quarantined until an approved malware scanner is available.",
            "scanning": "File is quarantined while the security scan is running.",
            "clean": "Security scan passed. Download is available to authorized users.",
            "rejected": "Security scan rejected this file. Download is blocked.",
            "failed": "Security scan or file integrity check failed. Download is blocked.",
        }.get(item.scan_status, "File is quarantined until its security status is known."),
    }


def list_incident_evidence(db: Session, incident: Incident, actor_id) -> list[dict]:
    rows = db.execute(
        select(EvidenceObject, IncidentEvidence.linked_at)
        .join(IncidentEvidence, IncidentEvidence.evidence_id == EvidenceObject.id)
        .where(IncidentEvidence.incident_id == incident.id)
        .order_by(EvidenceObject.uploaded_at.desc())
    ).all()
    for evidence, _linked_at in rows:
        _audit(db, actor_id, "INCIDENT_EVIDENCE_METADATA_VIEWED", incident, evidence, evidence.scan_status)
    if rows:
        db.commit()
    return [_public_record(db, evidence, linked_at) for evidence, linked_at in rows]


def get_incident_evidence(db: Session, incident: Incident, evidence_ref: str) -> tuple[EvidenceObject, dict]:
    row = db.execute(
        select(EvidenceObject, IncidentEvidence.linked_at)
        .join(IncidentEvidence, IncidentEvidence.evidence_id == EvidenceObject.id)
        .where(IncidentEvidence.incident_id == incident.id, EvidenceObject.evidence_ref == evidence_ref)
    ).first()
    if row is None:
        raise EvidenceError(404, "Evidence was not found for this incident.")
    return row[0], _public_record(db, row[0], row[1])


def upload_incident_evidence(db: Session, incident: Incident, actor_id, filename: str, content: bytes,
                             settings: Settings | None = None) -> dict:
    config = settings or get_settings()
    if len(content) == 0:
        raise EvidenceError(422, "Evidence file is empty.")
    if len(content) > config.evidence_max_upload_bytes:
        raise EvidenceError(413, "Evidence file exceeds the configured upload limit.")
    original_filename = safe_filename(filename)
    media_type = detect_media_type(original_filename, content)
    digest = sha256(content).hexdigest()
    duplicate = db.execute(
        select(EvidenceObject.id).join(IncidentEvidence, IncidentEvidence.evidence_id == EvidenceObject.id)
        .where(IncidentEvidence.incident_id == incident.id, EvidenceObject.sha256 == digest)
    ).first()
    if duplicate:
        raise EvidenceError(409, "This file is already attached to this incident.")

    quarantine = _private_directory(config)
    storage_key = f"{uuid4().hex}.bin"
    path = _persist_private(quarantine, storage_key, content)
    item = EvidenceObject(
        evidence_ref=f"EVD-{uuid4().hex[:16].upper()}", original_filename=original_filename,
        detected_media_type=media_type, file_size=len(content), sha256=digest, storage_key=storage_key,
        uploaded_by_id=actor_id, scan_status="scanning", lifecycle_status="quarantined",
    )
    db.add(item)
    try:
        db.flush()
        link = IncidentEvidence(incident_id=incident.id, evidence_id=item.id, content_sha256=digest,
                                linked_by_id=actor_id)
        db.add(link)
        db.flush()
        _audit(db, actor_id, "INCIDENT_EVIDENCE_UPLOADED", incident, item, "quarantined")
        db.commit()
    except IntegrityError:
        db.rollback()
        path.unlink(missing_ok=True)
        raise EvidenceError(409, "This evidence file is already attached to this incident.") from None
    except Exception:
        db.rollback()
        path.unlink(missing_ok=True)
        raise
    _apply_scan(db, incident, item, actor_id, config, path=path)
    linked_at = db.scalar(select(IncidentEvidence.linked_at).where(
        IncidentEvidence.incident_id == incident.id, IncidentEvidence.evidence_id == item.id
    ))
    return _public_record(db, item, linked_at or item.uploaded_at)


def _apply_scan(db: Session, incident: Incident, item: EvidenceObject, actor_id,
                settings: Settings, *, path: Path | None = None) -> None:
    try:
        target = path or _stored_path(item.storage_key, settings)
        status_value, error_code = _scan(target, settings)
    except EvidenceError:
        status_value, error_code = "failed", "file_unavailable"
    item.scan_status = status_value
    item.lifecycle_status = "available" if status_value == "clean" else "rejected" if status_value == "rejected" else "quarantined"
    item.scan_error_code = error_code
    item.scanned_at = datetime.now(UTC) if status_value in {"clean", "rejected", "failed"} else None
    _audit(db, actor_id, "INCIDENT_EVIDENCE_SCAN_STATUS_UPDATED", incident, item, status_value, details=error_code)
    db.commit()


def rescan_incident_evidence(db: Session, incident: Incident, evidence_ref: str, actor_id,
                             settings: Settings | None = None) -> dict:
    config = settings or get_settings()
    item, _ = get_incident_evidence(db, incident, evidence_ref)
    if item.scan_status == "clean" and item.lifecycle_status == "available":
        raise EvidenceError(409, "This evidence has already passed scanning and is available.")
    _apply_scan(db, incident, item, actor_id, config)
    refreshed, metadata = get_incident_evidence(db, incident, evidence_ref)
    _audit(db, actor_id, "INCIDENT_EVIDENCE_LIFECYCLE_CHANGED", incident, refreshed, refreshed.lifecycle_status)
    db.commit()
    return metadata


def authorize_download(db: Session, incident: Incident, evidence_ref: str, actor_id,
                       settings: Settings | None = None) -> tuple[EvidenceObject, Path, dict]:
    item, metadata = get_incident_evidence(db, incident, evidence_ref)
    if item.scan_status != "clean" or item.lifecycle_status != "available":
        raise EvidenceError(409, "Evidence is not available for download until a security scan reports clean.")
    path = _stored_path(item.storage_key, settings)
    digest = sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != item.sha256:
        item.scan_status = "failed"
        item.lifecycle_status = "quarantined"
        item.scan_error_code = "integrity_mismatch"
        _audit(db, actor_id, "INCIDENT_EVIDENCE_INTEGRITY_FAILURE", incident, item, "failed")
        db.commit()
        raise EvidenceError(409, "Evidence integrity verification failed; the file is unavailable.")
    _audit(db, actor_id, "INCIDENT_EVIDENCE_DOWNLOADED", incident, item, "clean")
    db.commit()
    return item, path, metadata


def upload_coordination_attachment(db: Session, request: CoordinationRequest, response_id, actor_id,
                                   filename: str, content: bytes,
                                   settings: Settings | None = None) -> dict:
    """Persist a request-scoped private file; it remains quarantined unless scan passes."""
    config = settings or get_settings()
    if not content:
        raise EvidenceError(422, "Evidence file is empty.")
    if len(content) > config.evidence_max_upload_bytes:
        raise EvidenceError(413, "Evidence file exceeds the configured upload limit.")
    original_filename = safe_filename(filename)
    media_type = detect_media_type(original_filename, content)
    digest = sha256(content).hexdigest()
    duplicate = db.scalar(select(CoordinationAttachment.id).where(
        CoordinationAttachment.request_id == request.id,
        CoordinationAttachment.response_id == response_id,
        CoordinationAttachment.sha256 == digest,
        CoordinationAttachment.withdrawn_at.is_(None),
    ))
    if duplicate:
        raise EvidenceError(409, "This file is already attached in this request section.")

    path = _persist_private(_private_directory(config), f"{uuid4().hex}.bin", content)
    item = EvidenceObject(evidence_ref=f"EVD-{uuid4().hex[:16].upper()}",
        original_filename=original_filename, detected_media_type=media_type,
        file_size=len(content), sha256=digest, storage_key=path.name,
        uploaded_by_id=actor_id, scan_status="scanning", lifecycle_status="quarantined")
    db.add(item)
    try:
        db.flush()
        link = CoordinationAttachment(request_id=request.id, response_id=response_id,
            evidence_id=item.id, sha256=digest, uploaded_by_id=actor_id)
        db.add(link)
        db.flush()
        record_audit(db, user_id=actor_id, action="COORDINATION_ATTACHMENT_UPLOADED",
            record_type="coordination_request", record_ref=request.request_ref,
            new_value={"evidence_ref": item.evidence_ref, "file_size": item.file_size,
                       "scope": "response" if response_id else "request"})
        db.commit()
    except IntegrityError:
        db.rollback()
        path.unlink(missing_ok=True)
        raise EvidenceError(409, "This file is already attached in this request section.") from None
    except Exception:
        db.rollback()
        path.unlink(missing_ok=True)
        raise

    status_value, error_code = _scan(path, config)
    item.scan_status = status_value
    item.lifecycle_status = "available" if status_value == "clean" else "rejected" if status_value == "rejected" else "quarantined"
    item.scan_error_code = error_code
    item.scanned_at = datetime.now(UTC) if status_value in {"clean", "rejected", "failed"} else None
    record_audit(db, user_id=actor_id, action="COORDINATION_ATTACHMENT_SCAN_UPDATED",
        record_type="coordination_request", record_ref=request.request_ref,
        new_value={"evidence_ref": item.evidence_ref, "scan_status": item.scan_status})
    db.commit()
    return {"attachment_id": link.id, "evidence_ref": item.evidence_ref,
        "original_filename": item.original_filename, "detected_media_type": item.detected_media_type,
        "file_size": item.file_size, "sha256": item.sha256, "uploaded_by": _uploader_name(db, item),
        "uploaded_at": item.uploaded_at, "scan_status": item.scan_status,
        "lifecycle_status": item.lifecycle_status, "scan_message": _scan_message(item.scan_status),
        "withdrawn": False}


def _uploader_name(db: Session, item: EvidenceObject) -> str:
    uploader = db.get(AppUser, item.uploaded_by_id)
    return uploader.full_name if uploader else "Unavailable"


def _scan_message(status_value: str) -> str:
    return {
        "awaiting_scan": "File is quarantined until an approved malware scanner is available.",
        "scanning": "File is quarantined while the security scan is running.",
        "clean": "Security scan passed. Download is available to authorized users.",
        "rejected": "Security scan rejected this file. Download is blocked.",
        "failed": "Security scan or file integrity check failed. Download is blocked.",
    }.get(status_value, "File is quarantined until its security status is known.")


def get_coordination_attachment(db: Session, request_id, attachment_id):
    row = db.execute(select(CoordinationAttachment, EvidenceObject)
        .join(EvidenceObject, EvidenceObject.id == CoordinationAttachment.evidence_id)
        .where(CoordinationAttachment.request_id == request_id,
               CoordinationAttachment.id == attachment_id,
               CoordinationAttachment.withdrawn_at.is_(None))).first()
    if row is None:
        raise EvidenceError(404, "Attachment was not found for this request.")
    link, item = row
    return link, item, {"attachment_id": link.id, "evidence_ref": item.evidence_ref,
        "original_filename": item.original_filename, "detected_media_type": item.detected_media_type,
        "file_size": item.file_size, "sha256": item.sha256, "uploaded_by": _uploader_name(db, item),
        "uploaded_at": item.uploaded_at, "scan_status": item.scan_status,
        "lifecycle_status": item.lifecycle_status, "scan_message": _scan_message(item.scan_status),
        "withdrawn": False}


def authorize_coordination_download(db: Session, link: CoordinationAttachment, item: EvidenceObject,
                                    actor_id, request_ref: str,
                                    settings: Settings | None = None) -> Path:
    if item.scan_status != "clean" or item.lifecycle_status != "available":
        raise EvidenceError(409, "Attachment is unavailable until a security scan reports clean.")
    path = _stored_path(item.storage_key, settings)
    digest = sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != item.sha256 or digest.hexdigest() != link.sha256:
        item.scan_status, item.lifecycle_status, item.scan_error_code = "failed", "quarantined", "integrity_mismatch"
        record_audit(db, user_id=actor_id, action="COORDINATION_ATTACHMENT_INTEGRITY_FAILURE",
            record_type="coordination_request", record_ref=request_ref,
            new_value={"evidence_ref": item.evidence_ref, "scan_status": "failed"})
        db.commit()
        raise EvidenceError(409, "Attachment integrity verification failed; the file is unavailable.")
    record_audit(db, user_id=actor_id, action="COORDINATION_ATTACHMENT_DOWNLOADED",
        record_type="coordination_request", record_ref=request_ref,
        new_value={"evidence_ref": item.evidence_ref})
    db.commit()
    return path


def rescan_coordination_attachment(db: Session, link: CoordinationAttachment, item: EvidenceObject,
                                  actor_id, request_ref: str,
                                  settings: Settings | None = None) -> dict:
    config = settings or get_settings()
    if link.withdrawn_at is not None:
        raise EvidenceError(409, "A withdrawn attachment cannot be rescanned.")
    if item.scan_status == "clean" and item.lifecycle_status == "available":
        raise EvidenceError(409, "This attachment has already passed scanning and is available.")
    try:
        path = _stored_path(item.storage_key, config)
        digest = sha256()
        with path.open("rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != item.sha256 or digest.hexdigest() != link.sha256:
            raise EvidenceError(409, "Attachment integrity verification failed; the file remains unavailable.")
        status_value, error_code = _scan(path, config)
    except EvidenceError as exc:
        status_value, error_code = "failed", "integrity_or_storage_failure"
        safe_message = exc.detail
    else:
        safe_message = _scan_message(status_value)
    item.scan_status = status_value
    item.lifecycle_status = "available" if status_value == "clean" else "rejected" if status_value == "rejected" else "quarantined"
    item.scan_error_code = error_code
    item.scanned_at = datetime.now(UTC) if status_value in {"clean", "rejected", "failed"} else None
    record_audit(db, user_id=actor_id, action="COORDINATION_ATTACHMENT_RESCAN_COMPLETED",
        record_type="coordination_request", record_ref=request_ref,
        new_value={"evidence_ref": item.evidence_ref, "scan_status": status_value})
    db.commit()
    return {"scan_status": item.scan_status, "lifecycle_status": item.lifecycle_status,
        "scan_message": safe_message}
