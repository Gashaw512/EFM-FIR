import pytest

from app.core.permissions import ROLE_PERMISSIONS

# (method, path) -> roles that must be allowed (all others must get 403)
ADMIN = {"admin"}
INCIDENT_VIEWERS = {"manager", "supervisor", "officer", "readonly"}
OVERSIGHT_VIEWERS = INCIDENT_VIEWERS | {"admin"}
ENDPOINTS = [
    ("GET", "/api/users", ADMIN),
    ("GET", "/api/users/roles", ADMIN),
    ("GET", "/api/dashboard/summary", OVERSIGHT_VIEWERS),
    ("GET", "/api/dashboard/charts", OVERSIGHT_VIEWERS),
    ("GET", "/api/dashboard/recent-incidents", OVERSIGHT_VIEWERS),
    ("GET", "/api/reference/fraud-types", OVERSIGHT_VIEWERS),
    ("GET", "/api/reference/statuses", OVERSIGHT_VIEWERS),
    ("GET", "/api/entities", {"manager", "supervisor", "officer", "readonly"}),
    ("GET", "/api/victims", {"manager", "supervisor"}),
    ("POST", "/api/entities/search", {"supervisor", "officer"}),
    ("POST", "/api/victims/search", {"supervisor", "officer"}),
    ("POST", "/api/indicators/search", {"manager", "supervisor", "officer"}),
    ("GET", "/api/admin/system-health", ADMIN),
    ("GET", "/api/admin/system-health/history", ADMIN),
    ("GET", "/api/admin/system-health/logs", ADMIN),
]
ALL = {"admin", "manager", "supervisor", "officer", "readonly"}


@pytest.mark.parametrize("method,path,allowed", ENDPOINTS)
def test_endpoint_authorization_matrix(client, actors, method, path, allowed):
    assert client.request(method, path).status_code == 401  # anonymous
    for key in ALL:
        res = client.request(method, path, headers=actors["headers"][key],
                             json={"value": "synthetic-lookup", "indicator_type": "Other"} if method == "POST" else None)
        # Authorized requests may fail request validation for an empty lookup payload, but must pass RBAC.
        expected = {200, 422} if key in allowed else {403}
        assert res.status_code in expected, f"{key} on {path}: {res.status_code}"


def test_permissions_reported_by_me_match_catalog(client, actors):
    role_of = {"admin": "System Administrator", "manager": "EFM Manager", "supervisor": "EFM Supervisor",
               "officer": "EFM Officer", "readonly": "Read-Only EFM User"}
    for key, role in role_of.items():
        me = client.get("/api/auth/me", headers=actors["headers"][key]).json()
        assert set(me["permissions"]) == set(ROLE_PERMISSIONS[role])


def test_only_expected_roles_hold_sensitive_permissions():
    holders = lambda p: {r for r, perms in ROLE_PERMISSIONS.items() if p in perms}  # noqa: E731
    assert holders("user.manage") == {"System Administrator"}
    assert holders("audit.view") == {"System Administrator"}
    assert holders("system.health.manage") == {"System Administrator"}
    assert holders("incident.create") == {"EFM Officer"}
    assert holders("export.records") == {"EFM Manager"}
    assert holders("incident.oversight.view") == {"System Administrator"}
    assert "System Administrator" not in holders("incident.create") | holders("incident.edit") | holders("incident.review")
    assert "Read-Only EFM User" not in holders("incident.edit") | holders("incident.review") | holders("incident.create")
    assert "System Administrator" not in holders("entity.sensitive.view") | holders("victim.sensitive.view") | holders("indicator.reveal")
    assert "Read-Only EFM User" not in holders("victim.search") | holders("indicator.search") | holders("indicator.reveal")


def test_rbac_sync_is_idempotent(db):
    from sqlalchemy import func, select

    from app.models import RolePermission
    from app.services.rbac import sync_rbac

    before = db.scalar(select(func.count()).select_from(RolePermission))
    sync_rbac(db)
    db.commit()
    assert db.scalar(select(func.count()).select_from(RolePermission)) == before
