from __future__ import annotations

from uuid import uuid4

from sqlalchemy import Column, Integer, MetaData, Table

from app.core.permissions import PERMISSIONS, ROLE_PERMISSIONS
from app.models import AppUser, Permission, Role, RolePermission, UserRole
from scripts.seed_intelligence_demo import (
    DEMO_USERS,
    DEMO_RBAC_BASELINE_TABLES,
    ensure_demo_rbac_baseline,
    missing_rbac_baseline,
    populated_non_rbac_tables,
    seed_demo_accounts,
)


class _CountOnlySession:
    def __init__(self, counts: dict[str, int]):
        self.counts = counts

    def scalar(self, statement):
        table = statement.get_final_froms()[0]
        return self.counts.get(table.name, 0)


def test_only_rbac_catalog_rows_are_tolerated_as_fresh_database_baseline():
    metadata = MetaData()
    tables = [Table(name, metadata, Column("id", Integer)) for name in (
        "permissions", "roles", "role_permissions", "app_users", "incidents", "victims"
    )]
    session = _CountOnlySession({
        "permissions": 25,
        "roles": 5,
        "role_permissions": 46,
        "app_users": 0,
        "incidents": 0,
        "victims": 0,
    })

    assert DEMO_RBAC_BASELINE_TABLES == {"roles", "permissions", "role_permissions"}
    assert populated_non_rbac_tables(session, tables) == []


def test_any_user_or_business_rows_still_block_initial_demo_seeding():
    metadata = MetaData()
    tables = [Table(name, metadata, Column("id", Integer)) for name in (
        "permissions", "roles", "role_permissions", "app_users", "incidents"
    )]
    session = _CountOnlySession({"permissions": 3, "roles": 2, "role_permissions": 4, "app_users": 1})

    assert populated_non_rbac_tables(session, tables) == ["app_users"]
    session.counts.update(app_users=0, incidents=1)
    assert populated_non_rbac_tables(session, tables) == ["incidents"]


def test_rbac_delta_is_additive_and_preserves_existing_catalog_and_custom_grants():
    existing_permissions = set(PERMISSIONS) | {"local.custom.permission"}
    existing_roles = set(ROLE_PERMISSIONS) | {"Local Custom Role"}
    existing_links = {
        (role_name, code)
        for role_name, codes in ROLE_PERMISSIONS.items()
        for code in codes
    } | {("Local Custom Role", "local.custom.permission")}
    existing_links.remove(("EFM Officer", "incident.create"))

    missing_permissions, missing_roles, missing_links = missing_rbac_baseline(
        existing_permissions, existing_roles, existing_links
    )

    assert missing_permissions == set()
    assert missing_roles == set()
    assert missing_links == {("EFM Officer", "incident.create")}
    # Delta calculation never requests removal of any preexisting records.
    assert "local.custom.permission" in existing_permissions
    assert ("Local Custom Role", "local.custom.permission") in existing_links


class _RbacSession:
    """Small in-memory session double; these tests never connect to PostgreSQL."""

    def __init__(self):
        self.roles = [Role(id=uuid4(), name=name) for name in ROLE_PERMISSIONS]
        self.permissions = [Permission(id=uuid4(), code=code, description=description)
                            for code, description in PERMISSIONS.items()]
        self.links = {
            (role.name, code)
            for role in self.roles
            for code in ROLE_PERMISSIONS[role.name]
        }
        self.links.remove(("EFM Officer", "incident.create"))
        self.added = []
        self.users = []
        self.user_roles = []

    def scalars(self, statement):
        entity = statement.column_descriptions[0]["entity"]
        return list(self.roles if entity is Role else self.permissions)

    def execute(self, _statement):
        class _Rows:
            def all(inner_self):
                return list(self.links)
        return _Rows()

    def add(self, row):
        self.added.append(row)
        if isinstance(row, Role):
            self.roles.append(row)
        elif isinstance(row, Permission):
            self.permissions.append(row)
        elif isinstance(row, RolePermission):
            role = next(item for item in self.roles if item.id == row.role_id)
            permission = next(item for item in self.permissions if item.id == row.permission_id)
            self.links.add((role.name, permission.code))
        elif isinstance(row, AppUser):
            self.users.append(row)
        elif isinstance(row, UserRole):
            self.user_roles.append(row)
            user = next(item for item in self.users if item.id == row.user_id)
            role = next(item for item in self.roles if item.id == row.role_id)
            row.user = user
            row.role = role
            user.roles.append(row)

    def scalar(self, statement):
        entity = statement.column_descriptions[0].get("entity")
        if entity is AppUser:
            username = statement.whereclause.right.value
            return next((user for user in self.users if user.username == username), None)
        if entity is Role:
            name = statement.whereclause.right.value
            return next((role for role in self.roles if role.name == name), None)
        return 0

    def flush(self):
        for row in self.added:
            if isinstance(row, (Role, Permission, AppUser)) and row.id is None:
                row.id = uuid4()


def test_ensure_demo_rbac_only_adds_missing_grant_and_never_deletes():
    session = _RbacSession()
    existing_link_count = len(session.links)

    ensure_demo_rbac_baseline(session)

    assert len(session.links) == existing_link_count + 1
    assert ("EFM Officer", "incident.create") in session.links
    assert len(session.roles) == len(ROLE_PERMISSIONS)
    assert len(session.permissions) == len(PERMISSIONS)
    assert len(session.added) == 1
    assert isinstance(session.added[0], RolePermission)


def test_synthetic_supervisor_and_manager_are_created_with_existing_role_templates(monkeypatch):
    from scripts import seed_intelligence_demo as seeder

    session = _RbacSession()
    monkeypatch.setattr(seeder, "hash_password", lambda _password: "synthetic-test-hash")
    monkeypatch.setattr(seeder, "record_audit", lambda *_args, **_kwargs: None)

    assert seed_demo_accounts(session) is True
    assert {user.username for user in session.users} == {name for name, *_ in DEMO_USERS}
    assert all(user.is_active and user.password_hash == "synthetic-test-hash" for user in session.users)
    roles_by_id = {role.id: role.name for role in session.roles}
    assert {
        (next(user.username for user in session.users if user.id == link.user_id), roles_by_id[link.role_id])
        for link in session.user_roles
    } == {("demo.supervisor", "EFM Supervisor"), ("demo.manager", "EFM Manager")}
    added_count = len(session.added)
    assert seed_demo_accounts(session) is False
    assert len(session.added) == added_count
