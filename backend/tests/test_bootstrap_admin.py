from sqlalchemy import select

from app.models import AppUser, AuditLog
from scripts.create_admin import main
from tests.conftest import login


def test_bootstrap_creates_admin_once(monkeypatch, client, db):
    monkeypatch.setenv("EFM_ADMIN_PASSWORD", "Bootstrap-Pass-2026")
    assert main(["--username", "First.Admin", "--full-name", "First Admin"]) == 0
    res = login(client, "first.admin", "Bootstrap-Pass-2026")
    assert res.status_code == 200
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {res.json()['access_token']}"}).json()
    assert me["roles"] == ["System Administrator"]
    assert main(["--username", "second", "--full-name", "Second"]) == 1  # refuses: admin exists
    assert db.scalar(select(AppUser.id).where(AppUser.username == "second")) is None
    assert main(["--username", "second", "--full-name", "Second", "--allow-additional"]) == 0
    audit = db.scalars(select(AuditLog).where(AuditLog.action == "ADMIN_BOOTSTRAPPED")).all()
    assert len(audit) == 2 and "Bootstrap-Pass-2026" not in str([a.details for a in audit])


def test_bootstrap_rejects_weak_password(monkeypatch, db):
    monkeypatch.setenv("EFM_ADMIN_PASSWORD", "weak")
    assert main(["--username", "weak.admin", "--full-name", "Weak"]) == 1
    assert db.scalar(select(AppUser.id).where(AppUser.username == "weak.admin")) is None
