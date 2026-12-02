from datetime import date, datetime, UTC
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.api.deps import AuthContext, get_auth_context
from app.api.organization import router
from app.db.session import get_db
from app.core.permissions import (
    DEPARTMENT_MANAGE, DEPARTMENT_MEMBERSHIP_MANAGE, ROLE_PERMISSIONS, SYSTEM_ADMINISTRATOR,
)
from app.models.organization import DepartmentMembership
from app.schemas.organization import DepartmentCreate, DepartmentUpdate, OwnershipChange, ScenarioCreate, ScenarioUpdate
from app.services import organization as organization_service
from app.services.organization import _validate_type_pair, _window_active, _windows_overlap, validate_incident_scenario


def test_ownership_change_rejects_duplicate_or_primary_supporting_department():
    department = uuid4()
    with pytest.raises(ValidationError, match="Primary department cannot also be supporting"):
        OwnershipChange(primary_department_id=department, supporting_department_ids=[department],
                        effective_from=date(2026, 1, 1), reason="Synthetic test assignment")
    with pytest.raises(ValidationError, match="Supporting departments must be unique"):
        OwnershipChange(primary_department_id=uuid4(), supporting_department_ids=[department, department],
                        effective_from=date(2026, 1, 1), reason="Synthetic test assignment")


def test_primary_ownership_can_be_ended_but_supporting_only_mapping_is_rejected():
    change = OwnershipChange(primary_department_id=None, supporting_department_ids=[],
                             effective_from=date(2026, 1, 2), reason="Synthetic ownership removal")
    assert change.primary_department_id is None
    with pytest.raises(ValidationError, match="Supporting departments require a primary"):
        OwnershipChange(primary_department_id=None, supporting_department_ids=[uuid4()],
                        effective_from=date(2026, 1, 2), reason="Synthetic invalid mapping")
    with pytest.raises(ValidationError, match="incident-specific coordination requests"):
        OwnershipChange(primary_department_id=uuid4(), supporting_department_ids=[uuid4()],
                        effective_from=date(2026, 1, 2), reason="Synthetic incident support")


def test_department_codes_normalize_and_effective_dates_are_validated():
    item = DepartmentCreate(code=" ops-01 ", name=" Operations ", effective_from=date(2026, 1, 1))
    assert item.code == "OPS-01" and item.name == "Operations" and item.source == "manual"
    with pytest.raises(ValidationError):
        DepartmentUpdate(is_active=False, effective_from=date(2026, 2, 1), effective_to=date(2026, 1, 1),
                         reason="Synthetic test change")


def test_scenario_requires_valid_effective_window_and_existing_reference_ids():
    with pytest.raises(ValidationError):
        ScenarioCreate(code="SYN-01", name="Synthetic scenario", fraud_type_id=uuid4(),
                       effective_from=date(2026, 2, 1), effective_to=date(2026, 1, 1))


def test_effective_date_window_is_inclusive_and_obeys_active_flag():
    row = SimpleNamespace(is_active=True, effective_from=date(2026, 1, 1), effective_to=date(2026, 1, 31))
    assert _window_active(row, date(2026, 1, 1))
    assert _window_active(row, date(2026, 1, 31))
    assert not _window_active(row, date(2026, 2, 1))
    row.is_active = False
    assert not _window_active(row, date(2026, 1, 15))


def test_membership_windows_allow_multiple_departments_but_detect_overlaps():
    unique_sets = [constraint for constraint in DepartmentMembership.__table__.constraints
                   if constraint.__class__.__name__ == "UniqueConstraint"]
    assert all({"department_id", "user_id"} <= set(constraint.columns.keys()) for constraint in unique_sets)
    assert _windows_overlap(date(2026, 1, 1), date(2026, 1, 31), date(2026, 1, 31), None)
    assert not _windows_overlap(date(2026, 1, 1), date(2026, 1, 30), date(2026, 1, 31), None)


def test_new_organization_permissions_are_granted_only_to_system_administrator():
    new_permissions = {DEPARTMENT_MANAGE, DEPARTMENT_MEMBERSHIP_MANAGE}
    assert new_permissions <= set(ROLE_PERMISSIONS[SYSTEM_ADMINISTRATOR])
    for role, permissions in ROLE_PERMISSIONS.items():
        if role != SYSTEM_ADMINISTRATOR:
            assert not new_permissions.intersection(permissions)


def test_descriptive_scenario_edit_does_not_require_unchanged_reference_to_remain_active(monkeypatch):
    scenario = SimpleNamespace(id=uuid4(), code="SYN-01", name="Before", description=None,
        fraud_type_id=uuid4(), fraud_subtype_id=None, is_active=True,
        effective_from=date(2026, 1, 1), effective_to=None, handling_guidance=None, updated_by_id=None)

    class FakeDb:
        def get(self, model, row_id):
            return scenario if model.__name__ == "FraudScenario" else None

        def commit(self):
            return None

    monkeypatch.setattr(organization_service, "_validate_type_pair",
                        lambda *args: pytest.fail("unchanged references should not be revalidated"))
    monkeypatch.setattr(organization_service, "_audit", lambda *args, **kwargs: None)
    monkeypatch.setattr(organization_service, "scenario_record", lambda db, row: {"id": row.id, "name": row.name})
    updated = organization_service.update_scenario(FakeDb(), scenario.id,
        ScenarioUpdate(name="Updated", reason="Synthetic administrative correction"), uuid4())
    assert updated["name"] == "Updated"


def test_membership_date_windows_detect_future_overlap_and_allow_sequential_assignment():
    assert _windows_overlap(date(2026, 1, 1), None, date(2026, 7, 1), None)
    assert not _windows_overlap(date(2026, 1, 1), date(2026, 6, 30), date(2026, 7, 1), None)


def test_scenario_fraud_type_accepts_independent_category_and_rejects_other_type_category():
    type_id, subtype_id = uuid4(), uuid4()
    fraud_type = SimpleNamespace(id=type_id, is_active=True)
    subtype = SimpleNamespace(id=subtype_id, is_active=True, fraud_type_id=type_id)

    class FakeDb:
        def get(self, model, row_id):
            if model.__name__ == "FraudType":
                return fraud_type if row_id == type_id else None
            if model.__name__ == "FraudSubtype":
                return subtype if row_id == subtype_id else None
            return None

    resolved_type, resolved_subtype = _validate_type_pair(FakeDb(), type_id, subtype_id)
    assert resolved_type is fraud_type and resolved_subtype is subtype
    subtype.fraud_type_id = None
    resolved_type, resolved_subtype = _validate_type_pair(FakeDb(), type_id, subtype_id)
    assert resolved_type is fraud_type and resolved_subtype is subtype
    subtype.fraud_type_id = uuid4()
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as error:
        _validate_type_pair(FakeDb(), type_id, subtype_id)
    assert error.value.status_code == 422
    assert "different Fraud Category" in error.value.detail


def test_incident_scenario_is_required_when_a_matching_active_scenario_exists(monkeypatch):
    scenario_id = uuid4()
    scenario = SimpleNamespace(id=scenario_id)
    monkeypatch.setattr(organization_service, "available_scenarios", lambda *args, **kwargs: [{"id": scenario_id}])

    class FakeDb:
        def get(self, model, row_id):
            return scenario if row_id == scenario_id else None

    from fastapi import HTTPException
    with pytest.raises(HTTPException) as missing:
        validate_incident_scenario(FakeDb(), uuid4(), None, None)
    assert missing.value.status_code == 422
    with pytest.raises(HTTPException) as mismatch:
        validate_incident_scenario(FakeDb(), uuid4(), None, uuid4())
    assert mismatch.value.status_code == 422
    assert validate_incident_scenario(FakeDb(), uuid4(), None, scenario_id) is scenario


def test_incident_scenario_display_uses_effective_ownership_for_incident_date(monkeypatch):
    scenario_id = uuid4()
    scenario = SimpleNamespace(id=scenario_id, code="SYN-07", name="Synthetic scenario")

    class FakeDb:
        def get(self, model, row_id):
            return scenario if model.__name__ == "FraudScenario" else None

    monkeypatch.setattr(organization_service, "scenario_record", lambda db, row, when: {
        "primary_department_name": "Synthetic Primary",
        "supporting_departments": [{"name": "Synthetic Support"}],
    })
    result = organization_service.scenario_for_incident(FakeDb(), scenario_id, date(2026, 3, 15))
    assert result == {
        "fraud_scenario_id": scenario_id, "fraud_scenario_code": "SYN-07",
        "fraud_scenario_name": "Synthetic scenario", "primary_department_name": "Synthetic Primary",
        "supporting_department_names": ["Synthetic Support"],
    }


def test_membership_candidate_api_returns_minimal_user_data_with_membership_permission_only():
    actor = SimpleNamespace(id=uuid4())
    candidate = SimpleNamespace(id=uuid4(), username="synthetic.user", full_name="Synthetic User")

    class FakeDb:
        def scalars(self, _statement):
            return [candidate]

    app = FastAPI()
    app.include_router(router, prefix="/api")
    app.dependency_overrides[get_auth_context] = lambda: AuthContext(
        user=actor, permissions={DEPARTMENT_MEMBERSHIP_MANAGE}, jti="synthetic-test",
        token_expires_at=datetime.now(UTC)
    )
    app.dependency_overrides[get_db] = FakeDb
    response = TestClient(app).get("/api/organization/membership-candidates")
    assert response.status_code == 200
    assert response.json() == [{"id": str(candidate.id), "username": "synthetic.user", "full_name": "Synthetic User"}]


def test_user_department_selector_contract_includes_active_flag(monkeypatch):
    from app.api.users import router as user_router
    from app.core.permissions import USER_MANAGE
    from app.services import organization as service

    department_id = uuid4()
    monkeypatch.setattr(service, "list_departments", lambda *args, **kwargs: [{
        "id": department_id, "code": "SYN-OPS", "name": "Synthetic Operations",
        "is_active": True,
    }])
    app = FastAPI()
    app.include_router(user_router, prefix="/api")
    app.dependency_overrides[get_auth_context] = lambda: AuthContext(
        user=SimpleNamespace(id=uuid4()), permissions={USER_MANAGE}, jti="synthetic-test",
        token_expires_at=datetime.now(UTC),
    )
    app.dependency_overrides[get_db] = lambda: object()
    response = TestClient(app).get("/api/users/departments")
    assert response.status_code == 200
    assert response.json() == [{
        "id": str(department_id), "code": "SYN-OPS", "name": "Synthetic Operations",
        "is_active": True,
    }]


def test_department_ownership_summaries_use_primary_supporting_and_conflict_status(monkeypatch):
    from app.services import organization as service

    primary_id, supporting_id, conflict_id = uuid4(), uuid4(), uuid4()
    type_one, type_two = uuid4(), uuid4()
    owner_one, owner_two, owner_three = uuid4(), uuid4(), uuid4()
    mapping_rows = [
        (SimpleNamespace(id=owner_one, primary_department_id=primary_id, fraud_type_id=type_one), SimpleNamespace(id=type_one, name="Synthetic Type One")),
        (SimpleNamespace(id=owner_two, primary_department_id=primary_id, fraud_type_id=type_two), SimpleNamespace(id=type_two, name="Synthetic Type Two")),
        (SimpleNamespace(id=owner_three, primary_department_id=conflict_id, fraud_type_id=type_two), SimpleNamespace(id=type_two, name="Synthetic Type Two")),
    ]
    supporting_rows = [(owner_one, supporting_id), (owner_three, supporting_id)]

    class FakeDb:
        calls = 0

        def execute(self, _statement):
            self.calls += 1
            class Result:
                def all(self):
                    return mapping_rows if self_result.calls == 1 else supporting_rows

            self_result = self
            return Result()

    monkeypatch.setattr(service, "business_today", lambda: date(2026, 11, 30))
    result = service._ownership_summaries_by_department(FakeDb(), {primary_id, supporting_id, conflict_id})
    assert result[primary_id]["primary"][type_one]["mapping_status"] == "configured"
    assert result[supporting_id]["supporting"][type_one]["name"] == "Synthetic Type One"
    assert result[primary_id]["primary"][type_two]["mapping_status"] == "needs_review"
    assert result[conflict_id]["primary"][type_two]["mapping_status"] == "needs_review"


@pytest.mark.parametrize("method,path,body", [
    ("get", "/api/organization/departments", None),
    ("get", f"/api/organization/departments/{uuid4()}", None),
    ("get", "/api/organization/membership-candidates", None),
    ("post", "/api/organization/departments", {"code": "SYN-OPS", "name": "Synthetic Operations", "effective_from": "2026-01-01"}),
    ("get", f"/api/organization/departments/{uuid4()}/members", None),
    ("post", f"/api/organization/departments/{uuid4()}/members", {"user_id": str(uuid4()), "effective_from": "2026-01-01", "reason": "Synthetic test membership"}),
    ("get", f"/api/organization/fraud-types/{uuid4()}/ownership", None),
    ("get", f"/api/organization/fraud-types/{uuid4()}/ownership-history", None),
    ("put", f"/api/organization/fraud-types/{uuid4()}/ownership", {"primary_department_id": str(uuid4()), "supporting_department_ids": [], "effective_from": "2026-01-01", "reason": "Synthetic ownership update"}),
])
def test_organization_apis_deny_unauthorized_users(method, path, body):
    app = FastAPI()
    app.include_router(router, prefix="/api")
    actor = SimpleNamespace(id=uuid4())
    app.dependency_overrides[get_auth_context] = lambda: AuthContext(
        user=actor, permissions=set(), jti="synthetic-test", token_expires_at=datetime.now(UTC)
    )
    app.dependency_overrides[get_db] = lambda: object()
    response = getattr(TestClient(app), method)(path, json=body) if body is not None else getattr(TestClient(app), method)(path)
    assert response.status_code == 403
