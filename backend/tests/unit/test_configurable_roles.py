from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.core.permissions import (
    COORDINATION_CREATE, COORDINATION_RESPOND, COORDINATION_VIEW,
    DEPARTMENT_USER, INCIDENT_VIEW, SYSTEM_ADMINISTRATOR, USER_MANAGE,
)
from app.schemas.user import RoleCreate, RoleUpdate, UserCreate, UserUpdate
from app.services.rbac import category_for_user, permissions_for_user
from app.services.users import _validate_category_department, _validate_role_permissions


class Result:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows


class FakeRbacDb:
    def __init__(self, categories, rows=(), membership=True):
        self.categories = categories
        self.rows = rows
        self.membership = membership

    def scalars(self, _statement):
        return self.categories

    def execute(self, _statement):
        return Result(self.rows)

    def scalar(self, _statement):
        return uuid4() if self.membership else None


def test_role_schema_requires_category_and_permission_selection():
    role = RoleCreate(name="Synthetic Reviewer", category="EFM", permissions=["incident.view"])
    assert role.category == "EFM"
    with pytest.raises(ValidationError):
        RoleCreate(name="Synthetic Department", category="DEPARTMENT", permissions=[])
    with pytest.raises(ValidationError):
        RoleUpdate(reason="update only", is_active=None)


def test_department_roles_are_limited_to_request_scope_and_response():
    assert set(_validate_role_permissions(DEPARTMENT_USER, [COORDINATION_VIEW, COORDINATION_RESPOND])) == {
        COORDINATION_VIEW, COORDINATION_RESPOND,
    }
    with pytest.raises(HTTPException) as denied:
        _validate_role_permissions(DEPARTMENT_USER, [INCIDENT_VIEW, COORDINATION_VIEW])
    assert denied.value.status_code == 422


def test_custom_efm_role_cannot_configure_system_admin_or_sensitive_permission():
    with pytest.raises(HTTPException):
        _validate_role_permissions("EFM", [USER_MANAGE])
    with pytest.raises(HTTPException):
        _validate_role_permissions("EFM", ["victim.sensitive.view"])
    assert _validate_role_permissions("EFM", ["victim.sensitive.view"],
        grandfathered_sensitive={"victim.sensitive.view"}) == ["victim.sensitive.view"]
    with pytest.raises(HTTPException):
        _validate_role_permissions("EFM", ["victim.sensitive.view", "entity.sensitive.view"],
            grandfathered_sensitive={"victim.sensitive.view"})


def test_incident_linked_coordination_create_requires_incident_view_permission():
    with pytest.raises(HTTPException):
        _validate_role_permissions("EFM", [COORDINATION_CREATE, COORDINATION_VIEW])
    assert set(_validate_role_permissions("EFM", [COORDINATION_CREATE, COORDINATION_VIEW, INCIDENT_VIEW])) == {
        COORDINATION_CREATE, COORDINATION_VIEW, INCIDENT_VIEW,
    }


def test_user_creation_and_update_keep_existing_efm_defaults_and_reason_field():
    create = UserCreate(username="synthetic.user", full_name="Synthetic User", password="SyntheticPass123",
        roles=[SYSTEM_ADMINISTRATOR])
    assert create.user_category == "EFM"
    with pytest.raises(ValidationError):
        UserUpdate(roles=[])
    changed = UserUpdate(roles=["Department Request Participant"], user_category=DEPARTMENT_USER,
        department_id=uuid4(), reason="Synthetic access reassignment")
    assert changed.department_id is not None


def test_department_user_requires_active_membership():
    with pytest.raises(HTTPException) as denied:
        _validate_category_department(object(), DEPARTMENT_USER, None, [], required=True)
    assert denied.value.status_code == 422


def test_department_user_may_be_created_before_membership_is_assigned():
    # No membership is itself a valid account state; request-scope checks still fail closed.
    _validate_category_department(object(), DEPARTMENT_USER, None, [], required=False)


def test_permissions_fail_closed_for_missing_or_mixed_role_categories():
    assert category_for_user(FakeRbacDb([]), uuid4()) is None
    assert permissions_for_user(FakeRbacDb(["EFM", DEPARTMENT_USER]), uuid4()) == set()


def test_department_permissions_are_scoped_to_allowlist_and_active_membership():
    user_id = uuid4()
    rows = [
        (DEPARTMENT_USER, "Department Request Participant", True, COORDINATION_VIEW),
        (DEPARTMENT_USER, "Department Request Participant", True, COORDINATION_RESPOND),
        (DEPARTMENT_USER, "Corrupt Department Role", False, INCIDENT_VIEW),
    ]
    assert permissions_for_user(FakeRbacDb([DEPARTMENT_USER], rows, membership=True), user_id) == {
        COORDINATION_VIEW, COORDINATION_RESPOND,
    }
    assert permissions_for_user(FakeRbacDb([DEPARTMENT_USER], rows, membership=False), user_id) == set()


def test_protected_admin_permission_is_retained_only_on_system_administrator_template():
    user_id = uuid4()
    system_rows = [("EFM", SYSTEM_ADMINISTRATOR, True, USER_MANAGE)]
    assert permissions_for_user(FakeRbacDb(["EFM"], system_rows), user_id) == {USER_MANAGE}
    custom_rows = [("EFM", "Synthetic Custom Role", False, USER_MANAGE)]
    assert permissions_for_user(FakeRbacDb(["EFM"], custom_rows), user_id) == set()


def test_auth_me_passes_session_to_user_projection(monkeypatch):
    from app.api import auth as auth_api
    from app.api.deps import AuthContext

    user_id = uuid4()
    user = SimpleNamespace(id=user_id)
    projected = SimpleNamespace(id=user_id, username="synthetic.user", full_name="Synthetic User",
        email=None, roles=["EFM Officer"], user_category="EFM")
    session = object()
    called = {}
    monkeypatch.setattr("app.services.users._load", lambda db, candidate_id: user if candidate_id == user_id else None)
    def project(loaded, db):
        called["args"] = (loaded, db)
        return projected
    monkeypatch.setattr("app.services.users.to_out", project)
    ctx = AuthContext(user=user, permissions={INCIDENT_VIEW}, jti="synthetic-jti",
        token_expires_at=datetime.now(UTC), user_category="EFM")

    result = auth_api.me(ctx, session)

    assert called["args"] == (user, session)
    assert result.user_category == "EFM"
    assert result.permissions == [INCIDENT_VIEW]
