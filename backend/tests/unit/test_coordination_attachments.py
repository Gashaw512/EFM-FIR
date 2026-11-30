from uuid import uuid4

from sqlalchemy import ForeignKeyConstraint
from sqlalchemy.dialects import postgresql

from app.models import CoordinationAttachment, CoordinationResponse
from app.services.coordination import _department_scope_clause
from app.services.evidence import EvidenceError, detect_media_type, safe_filename
from app.services.users import _validate_category_department
from app.core.permissions import DEPARTMENT_USER


def test_attachment_model_has_request_and_composite_response_ownership():
    table = CoordinationAttachment.__table__
    foreign_keys = [constraint for constraint in table.constraints if isinstance(constraint, ForeignKeyConstraint)]
    composite = next(constraint for constraint in foreign_keys if len(constraint.elements) == 2)
    assert [element.parent.name for element in composite.elements] == ["response_id", "request_id"]
    assert [element.target_fullname for element in composite.elements] == [
        "coordination_responses.id", "coordination_responses.request_id",
    ]
    assert any(constraint.name == "uq_coordination_response_id_request" for constraint in CoordinationResponse.__table__.constraints)
    assert not any("storage_key" in column.name for column in table.columns)


def test_attachment_duplicate_indexes_are_scoped_by_request_or_response_and_active_state():
    indexes = {index.name: str(index.dialect_options["postgresql"].get("where")) for index in CoordinationAttachment.__table__.indexes}
    assert "response_id IS NULL" in indexes["uq_coordination_attachment_request_hash"]
    assert "withdrawn_at IS NULL" in indexes["uq_coordination_attachment_request_hash"]
    assert "response_id IS NOT NULL" in indexes["uq_coordination_attachment_response_hash"]
    assert "withdrawn_at IS NULL" in indexes["uq_coordination_attachment_response_hash"]


def test_department_user_without_membership_has_no_incident_request_scope():
    sql = str(_department_scope_clause(uuid4(), __import__("datetime").date.today()).compile(dialect=postgresql.dialect()))
    assert "department_memberships.user_id" in sql
    assert "departments.is_active" in sql
    assert "coordination_assignments.effective_to IS NULL" in sql
    _validate_category_department(object(), DEPARTMENT_USER, None, [], required=False)


def test_coordination_attachment_reuses_supported_content_validation():
    filename = safe_filename(r"C:\\synthetic\\report.pdf")
    assert filename == "report.pdf"
    assert detect_media_type(filename, b"%PDF-1.7\nSynthetic only") == "application/pdf"
    try:
        detect_media_type("report.pdf", b"not a PDF")
    except EvidenceError as error:
        assert error.status_code == 422
    else:
        raise AssertionError("A mismatched file signature should be rejected.")
