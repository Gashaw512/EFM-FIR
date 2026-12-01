from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.core.permissions import (
    DEPARTMENT_MANAGE, DEPARTMENT_MEMBERSHIP_MANAGE, EFM_MANAGER,
    EFM_OFFICER, EFM_SUPERVISOR, INCIDENT_VIEW, ROLE_PERMISSIONS,
    SYSTEM_ADMINISTRATOR,
)
from app.models import AppUser, DepartmentMembership, FraudType, FraudTypeOwnership, Incident
from app.models.organization import FraudTypeSupportingDepartment
from app.schemas.incident import IncidentCreate
from app.services.organization import _has_conflicting_owner_mappings
from app.services import coordination


def test_type_ownership_is_linked_to_existing_fraud_type_and_app_users():
    ownership_fk = next(iter(FraudTypeOwnership.__table__.c.fraud_type_id.foreign_keys))
    membership_fk = next(iter(DepartmentMembership.__table__.c.user_id.foreign_keys))
    incident_fk = next(iter(Incident.__table__.c.fraud_type_id.foreign_keys))
    assert ownership_fk.target_fullname == "fraud_types.id"
    assert membership_fk.target_fullname == "app_users.id"
    assert AppUser.__tablename__ == "app_users"
    assert incident_fk.target_fullname == "fraud_types.id"


def test_supporting_department_relationship_is_unique_per_ownership():
    primary_key_columns = set(FraudTypeSupportingDepartment.__table__.primary_key.columns.keys())
    assert primary_key_columns == {"ownership_id", "department_id"}


def test_identical_legacy_mappings_are_usable_and_conflicting_ones_require_review():
    primary, support = uuid4(), uuid4()
    same = [
        {"primary_department_id": primary, "supporting_departments": [{"id": support}]},
        {"primary_department_id": primary, "supporting_departments": [{"id": support}]},
    ]
    conflict = [same[0], {"primary_department_id": uuid4(), "supporting_departments": []}]
    assert not _has_conflicting_owner_mappings([])
    assert not _has_conflicting_owner_mappings(same)
    assert _has_conflicting_owner_mappings(conflict)


def test_department_and_coordination_grants_do_not_replace_existing_efm_access():
    assert DEPARTMENT_MANAGE in ROLE_PERMISSIONS[SYSTEM_ADMINISTRATOR]
    assert DEPARTMENT_MEMBERSHIP_MANAGE in ROLE_PERMISSIONS[SYSTEM_ADMINISTRATOR]
    for role in (EFM_MANAGER, EFM_SUPERVISOR, EFM_OFFICER):
        assert INCIDENT_VIEW in ROLE_PERMISSIONS[role]
    assert "fraud_scenario.manage" not in ROLE_PERMISSIONS[SYSTEM_ADMINISTRATOR]
    assert "fraud_scenario.ownership.manage" not in ROLE_PERMISSIONS[SYSTEM_ADMINISTRATOR]


def test_incident_registration_uses_existing_type_without_a_second_scenario_field():
    payload = IncidentCreate(
        registration_request_id=uuid4(), date_detected="2026-11-30", fraud_category_id=uuid4(),
        severity="Medium", brief_description="Synthetic test incident", financial_loss="0.00",
        fraud_scenario_id=str(uuid4()),
    )
    assert "fraud_scenario_id" not in IncidentCreate.model_fields
    assert not hasattr(payload, "fraud_scenario_id")


def test_consolidation_migration_preserves_legacy_links_and_does_not_drop_records():
    path = Path(__file__).parents[2] / "migrations" / "versions" / "0012_fraud_type_department_ownership.py"
    source = path.read_text(encoding="utf-8")
    assert "INSERT INTO fraud_type_ownership" in source
    assert "legacy_scenario_id" in source and "legacy_ownership_id" in source
    assert "fraud_type_supporting_departments" in source
    assert "DROP TABLE" not in source.upper()
    assert "DELETE FROM role_permissions" in source


@pytest.mark.parametrize(("decision", "expected"), [
    ("Accepted", "Reviewed"),
    ("Clarification Requested", "Clarification Requested"),
])
def test_department_response_review_supports_acceptance_and_clarification(monkeypatch, decision, expected):
    request_id, actor_id, author_id = uuid4(), uuid4(), uuid4()
    item = SimpleNamespace(id=request_id, status="Response Submitted", requested_by_id=uuid4())
    response = SimpleNamespace(id=uuid4(), sequence=1, author_id=author_id)
    assignment = SimpleNamespace(assigned_user_id=author_id)
    added = []

    class FakeDb:
        def scalar(self, _statement):
            return response

        def add(self, row):
            added.append(row)

    db = FakeDb()
    monkeypatch.setattr(coordination, "_visible_request", lambda *args, **kwargs: item)
    monkeypatch.setattr(coordination, "_current_assignment", lambda *args, **kwargs: assignment)
    monkeypatch.setattr(coordination, "_event", lambda *args, **kwargs: None)
    monkeypatch.setattr(coordination, "_commit", lambda *args, **kwargs: None)
    monkeypatch.setattr(coordination, "request_detail", lambda *args, **kwargs: {"status": item.status})

    result = coordination.review_response(db, request_id, decision, "Synthetic independent review reason", actor_id, {coordination.COORDINATION_REVIEW})
    assert result["status"] == expected
    assert item.status == expected
    assert len(added) == 1


def test_response_author_cannot_review_own_response(monkeypatch):
    request_id, author_id = uuid4(), uuid4()
    item = SimpleNamespace(id=request_id, status="Response Submitted", requested_by_id=uuid4())
    response = SimpleNamespace(id=uuid4(), sequence=1, author_id=author_id)
    assignment = SimpleNamespace(assigned_user_id=author_id)

    class FakeDb:
        def scalar(self, _statement):
            return response

    monkeypatch.setattr(coordination, "_visible_request", lambda *args, **kwargs: item)
    monkeypatch.setattr(coordination, "_current_assignment", lambda *args, **kwargs: assignment)
    with pytest.raises(HTTPException) as error:
        coordination.review_response(FakeDb(), request_id, "Accepted", "Synthetic review reason", author_id, {coordination.COORDINATION_REVIEW})
    assert error.value.status_code == 403


def test_reopen_requires_closed_request_and_preserves_reason_event(monkeypatch):
    request_id, actor_id = uuid4(), uuid4()
    item = SimpleNamespace(id=request_id, status="Closed", closed_by_id=uuid4(), closed_at=object(), closure_reason="Closed before")
    events = []
    monkeypatch.setattr(coordination, "_visible_request", lambda *args, **kwargs: item)
    monkeypatch.setattr(coordination, "_event", lambda _db, _item, _actor, event, reason, previous: events.append((event, reason, previous)))
    monkeypatch.setattr(coordination, "_commit", lambda *args, **kwargs: None)
    monkeypatch.setattr(coordination, "request_detail", lambda *args, **kwargs: {"status": item.status})

    assert coordination.reopen_request(object(), request_id, "Synthetic reopen reason", actor_id, {coordination.COORDINATION_CLOSE})["status"] == "Reopened"
    assert item.closed_by_id is None and item.closed_at is None and item.closure_reason is None
    assert events == [("REOPENED", "Synthetic reopen reason", "Closed")]

    item.status = "In Progress"
    with pytest.raises(HTTPException) as error:
        coordination.reopen_request(object(), request_id, "Synthetic reopen reason", actor_id, {coordination.COORDINATION_CLOSE})
    assert error.value.status_code == 409
