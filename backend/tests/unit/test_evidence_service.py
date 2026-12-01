from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
import shutil
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.core.config import Settings
from app.models import EvidenceObject, IncidentEvidence
from app.services import evidence
from app.services.evidence import EvidenceError


@pytest.fixture
def tmp_path():
    """Use a task-scoped workspace temp directory; host pytest temp ACL is restricted."""
    path = Path(__file__).resolve().parent / f".evidence-test-{uuid4().hex}"
    path.mkdir()
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


class _Result:
    def __init__(self, row=None):
        self.row = row

    def first(self):
        return self.row

    def all(self):
        return [self.row] if self.row else []


class _EvidenceDb:
    """Small in-memory unit double; it never opens a SQLAlchemy connection."""

    def __init__(self, *, duplicate=False, evidence_row=None):
        self.duplicate = duplicate
        self.evidence_row = evidence_row
        self.added = []
        self.commits = 0
        self.rollbacks = 0

    def execute(self, _statement):
        if self.evidence_row is not None:
            return _Result(self.evidence_row)
        return _Result((uuid4(),) if self.duplicate else None)

    def add(self, item):
        self.added.append(item)
        if isinstance(item, EvidenceObject):
            item.id = uuid4()
            item.uploaded_at = datetime.now(UTC)
        if isinstance(item, IncidentEvidence):
            item.linked_at = datetime.now(UTC)

    def flush(self):
        pass

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def scalar(self, _statement):
        return datetime.now(UTC)

    def get(self, _model, _key):
        return SimpleNamespace(full_name="Synthetic Officer")


def _settings(tmp_path: Path, *, scanner: str = "", maximum: int = 1024 * 1024) -> Settings:
    return Settings(
        database_url="postgresql+psycopg://local:local@127.0.0.1/efm_fir_test",
        field_encryption_key="x" * 32,
        hmac_lookup_key="y" * 32,
        evidence_storage_path=tmp_path / "private-evidence",
        evidence_max_upload_bytes=maximum,
        evidence_scanner_path=scanner,
    )


def _incident():
    return SimpleNamespace(id=uuid4(), incident_ref="SYN-INC-001")


def test_filename_is_display_only_and_traversal_is_removed():
    assert evidence.safe_filename(r"C:\\fakepath\\report.pdf") == "report.pdf"
    assert evidence.safe_filename("../../private.csv") == "private.csv"
    with pytest.raises(EvidenceError):
        evidence.safe_filename("malware.exe")


@pytest.mark.parametrize(("filename", "content", "expected"), [
    ("record.pdf", b"%PDF-1.7\nsynthetic", "application/pdf"),
    ("note.txt", b"synthetic evidence\n", "text/plain"),
    ("data.csv", b"date,amount\n2026-01-01,10\n", "text/csv"),
    ("photo.png", b"\x89PNG\r\n\x1a\nsynthetic", "image/png"),
    ("photo.webp", b"RIFF\x00\x00\x00\x00WEBPsynthetic", "image/webp"),
])
def test_detects_supported_content(filename, content, expected):
    assert evidence.detect_media_type(filename, content) == expected


def test_rejects_content_extension_mismatch_and_malformed_ooxml():
    with pytest.raises(EvidenceError, match="contents do not match"):
        evidence.detect_media_type("record.pdf", b"plain text")
    with pytest.raises(EvidenceError):
        evidence.detect_media_type("book.xlsx", b"PK\x03\x04not-a-zip")


def test_upload_is_private_quarantined_checksummed_and_audited_without_scanner(tmp_path, monkeypatch):
    db = _EvidenceDb()
    content = b"%PDF-1.7\nsynthetic evidence"
    result = evidence.upload_incident_evidence(
        db, _incident(), uuid4(), "source.pdf", content, _settings(tmp_path)
    )
    stored = next(item for item in db.added if isinstance(item, EvidenceObject))
    audit = [item for item in db.added if getattr(item, "action", None)]
    quarantine = tmp_path / "private-evidence" / "quarantine"
    files = list(quarantine.iterdir())
    assert result["scan_status"] == "awaiting_scan"
    assert result["lifecycle_status"] == "quarantined"
    assert result["sha256"] == sha256(content).hexdigest()
    assert "storage_key" not in result and "storage_path" not in result
    assert len(files) == 1 and files[0].read_bytes() == content
    assert stored.storage_key not in str(result)
    assert {event.action for event in audit} >= {
        "INCIDENT_EVIDENCE_UPLOADED", "INCIDENT_EVIDENCE_SCAN_STATUS_UPDATED"
    }
    assert all(content.decode() not in str(event.details) for event in audit)


def test_clean_scan_allows_download_and_checks_file_integrity(tmp_path, monkeypatch):
    settings = _settings(tmp_path, scanner="C:/approved/clamscan.exe")
    monkeypatch.setattr(evidence, "_scanner", lambda _settings: "approved-scanner")
    monkeypatch.setattr(evidence.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(returncode=0))
    incident = _incident()
    db = _EvidenceDb()
    content = b"%PDF-1.7\nclean synthetic file"
    created = evidence.upload_incident_evidence(db, incident, uuid4(), "clean.pdf", content, settings)
    stored = next(item for item in db.added if isinstance(item, EvidenceObject))
    assert created["scan_status"] == "clean"
    assert created["lifecycle_status"] == "available"

    # The query is constrained by incident ID and evidence reference. A row exists
    # only for the incident supplied to this lookup.
    evidence_id = stored.id
    link = next(item for item in db.added if isinstance(item, IncidentEvidence))
    db.evidence_row = (stored, link.linked_at)
    item, path, _ = evidence.authorize_download(db, incident, stored.evidence_ref, uuid4(), settings)
    assert item.id == evidence_id and path.read_bytes() == content


def test_rejected_or_unscanned_evidence_cannot_be_downloaded(tmp_path, monkeypatch):
    content = b"%PDF-1.7\nsynthetic"
    settings = _settings(tmp_path)
    path = evidence._persist_private(evidence._private_directory(settings), f"{uuid4().hex}.bin", content)
    item = EvidenceObject(
        id=uuid4(), evidence_ref="EVD-REJECTED", original_filename="bad.pdf", detected_media_type="application/pdf",
        file_size=len(content), sha256=sha256(content).hexdigest(), storage_key=path.name,
        uploaded_by_id=uuid4(), scan_status="rejected", lifecycle_status="rejected",
        uploaded_at=datetime.now(UTC),
    )
    db = _EvidenceDb(evidence_row=(item, datetime.now(UTC)))
    with pytest.raises(EvidenceError, match="security scan reports clean"):
        evidence.authorize_download(db, _incident(), item.evidence_ref, uuid4(), settings)


def test_evidence_id_from_another_incident_is_not_found():
    item = EvidenceObject(
        id=uuid4(), evidence_ref="EVD-OTHER", original_filename="record.pdf", detected_media_type="application/pdf",
        file_size=12, sha256="a" * 64, storage_key=f"{uuid4().hex}.bin", uploaded_by_id=uuid4(),
        scan_status="clean", lifecycle_status="available", uploaded_at=datetime.now(UTC),
    )
    db = _EvidenceDb(evidence_row=None)
    with pytest.raises(EvidenceError) as exc:
        evidence.get_incident_evidence(db, _incident(), item.evidence_ref)
    assert exc.value.status_code == 404


def test_duplicate_same_file_for_same_incident_is_rejected_before_storage(tmp_path):
    db = _EvidenceDb(duplicate=True)
    with pytest.raises(EvidenceError) as exc:
        evidence.upload_incident_evidence(db, _incident(), uuid4(), "record.pdf", b"%PDF-1.7\nfile", _settings(tmp_path))
    assert exc.value.status_code == 409
    assert not list(tmp_path.rglob("*.bin"))


def test_size_limit_and_public_directory_are_enforced(tmp_path):
    with pytest.raises(EvidenceError) as exc:
        evidence.upload_incident_evidence(_EvidenceDb(), _incident(), uuid4(), "large.pdf", b"x" * (1024 * 1024 + 1),
                                          _settings(tmp_path))
    assert exc.value.status_code == 413
    public = Path(evidence.__file__).resolve().parents[3] / "frontend" / "public" / "evidence-test"
    with pytest.raises(EvidenceError, match="outside the public"):
        evidence._private_directory(_settings(public.parent))


def test_role_catalog_grants_only_explicit_evidence_permissions():
    from app.core.permissions import ROLE_PERMISSIONS

    assert "incident.evidence.view" in ROLE_PERMISSIONS["EFM Officer"]
    assert "incident.evidence.upload" in ROLE_PERMISSIONS["EFM Officer"]
    assert "incident.evidence.view" in ROLE_PERMISSIONS["EFM Manager"]
    assert "incident.evidence.upload" not in ROLE_PERMISSIONS["EFM Manager"]
    assert "incident.evidence.view" not in ROLE_PERMISSIONS["System Administrator"]
    assert "incident.evidence.view" not in ROLE_PERMISSIONS["Read-Only EFM User"]


def test_scanner_malware_result_is_rejected_and_not_available(tmp_path, monkeypatch):
    settings = _settings(tmp_path, scanner="C:/approved/clamscan.exe")
    monkeypatch.setattr(evidence, "_scanner", lambda _settings: "approved-scanner")
    monkeypatch.setattr(evidence.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(returncode=1))
    result = evidence.upload_incident_evidence(
        _EvidenceDb(), _incident(), uuid4(), "rejected.pdf", b"%PDF-1.7\nsynthetic suspect", settings
    )
    assert result["scan_status"] == "rejected"
    assert result["lifecycle_status"] == "rejected"


@pytest.mark.parametrize("scanner_result", [
    SimpleNamespace(returncode=2),
    pytest.param("timeout", id="scanner-timeout"),
])
def test_scanner_failure_keeps_file_quarantined_and_blocks_download(tmp_path, monkeypatch, scanner_result):
    settings = _settings(tmp_path, scanner="C:/approved/clamscan.exe")
    monkeypatch.setattr(evidence, "_scanner", lambda _settings: "approved-scanner")

    def failed_scan(*_args, **_kwargs):
        if scanner_result == "timeout":
            raise evidence.subprocess.TimeoutExpired("approved-scanner", evidence.SCAN_TIMEOUT_SECONDS)
        return scanner_result

    monkeypatch.setattr(evidence.subprocess, "run", failed_scan)
    incident = _incident()
    db = _EvidenceDb()
    content = b"%PDF-1.7\\nsynthetic evidence"
    result = evidence.upload_incident_evidence(db, incident, uuid4(), "failed.pdf", content, settings)
    stored = next(item for item in db.added if isinstance(item, EvidenceObject))
    link = next(item for item in db.added if isinstance(item, IncidentEvidence))
    db.evidence_row = (stored, link.linked_at)

    assert result["scan_status"] == "failed"
    assert result["lifecycle_status"] == "quarantined"
    with pytest.raises(EvidenceError, match="not available for download"):
        evidence.authorize_download(db, incident, result["evidence_ref"], uuid4(), settings)


def test_unconfigured_scanner_is_never_discovered_from_path(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    assert evidence._scanner(_settings(tmp_path)) is None


def test_api_denies_evidence_operations_without_specific_permission():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api.deps import AuthContext, get_auth_context
    from app.api.incidents import router
    from app.db.session import get_db

    app = FastAPI()
    app.include_router(router, prefix="/api")
    user = SimpleNamespace(id=uuid4())
    auth = AuthContext(user=user, permissions={"incident.view", "incident.edit"},
                       jti="synthetic", token_expires_at=datetime.now(UTC))
    app.dependency_overrides[get_auth_context] = lambda: auth
    app.dependency_overrides[get_db] = lambda: object()
    client = TestClient(app)
    incident_id = str(uuid4())
    denied = [
        client.get(f"/api/incidents/{incident_id}/evidence"),
        client.get(f"/api/incidents/{incident_id}/evidence/EVD-UNKNOWN"),
        client.get(f"/api/incidents/{incident_id}/evidence/EVD-UNKNOWN/download"),
        client.post(f"/api/incidents/{incident_id}/evidence", files={"file": ("source.pdf", b"%PDF-1.7")}),
    ]
    assert [response.status_code for response in denied] == [403, 403, 403, 403]
