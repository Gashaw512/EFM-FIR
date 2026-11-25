import uuid

from sqlalchemy import select

from app.models import AuditLog


def test_reference_management_is_restricted_audited_and_relationship_checked(client, actors, db):
    officer = actors["headers"]["officer"]
    admin = actors["headers"]["admin"]
    denied = client.post("/api/reference/fraud-types", json={"name": "Synthetic Category"}, headers=officer)
    assert denied.status_code == 403

    created = client.post("/api/reference/fraud-types", json={"name": "Synthetic Approved Category", "code": "SYN01", "description": "Synthetic reference test type"}, headers=admin)
    assert created.status_code == 201, created.text
    category_id = created.json()["id"]
    subtype = client.post("/api/reference/fraud-subtypes", json={"fraud_type_id": category_id, "name": "Synthetic Type"}, headers=admin)
    assert subtype.status_code == 201, subtype.text
    invalid = client.post("/api/reference/fraud-subtypes", json={"fraud_type_id": str(uuid.uuid4()), "name": "Invalid Parent"}, headers=admin)
    assert invalid.status_code == 422

    channels = client.put("/api/reference/channels", json={"values": ["Approved Synthetic Channel"]}, headers=admin)
    assert channels.status_code == 200 and "Approved Synthetic Channel" in channels.json()
    assert "Approved Synthetic Channel" in client.get("/api/reference/channels", headers=officer).json()
    assert client.post("/api/reference/branches", json={"name": "Synthetic Test Branch", "code": "SYN-TST"}, headers=admin).status_code == 201

    actions = db.scalars(select(AuditLog.action).where(AuditLog.record_type == "reference")).all()
    assert "REFERENCE_FRAUD_CATEGORY_CREATED" in actions
    assert "REFERENCE_FRAUD_TYPE_CREATED" in actions
    assert "REFERENCE_CHANNELS_UPDATED" in actions


def test_new_fraud_type_code_is_unique_and_drives_read_only_id_preview(client, actors, db):
    admin = actors["headers"]["admin"]
    officer = actors["headers"]["officer"]
    created = client.post("/api/reference/fraud-types", json={
        "name": "Synthetic Mobile Banking Fraud", "code": "MBF", "description": "Synthetic test type",
    }, headers=admin)
    assert created.status_code == 201, created.text
    category_id = created.json()["id"]
    duplicate = client.post("/api/reference/fraud-types", json={
        "name": "Synthetic Other Type", "code": "MBF",
    }, headers=admin)
    assert duplicate.status_code == 409

    preview_url = f"/api/reference/fraud-types/{category_id}/incident-id-preview"
    preview = client.get(preview_url, headers=officer).json()
    assert preview["configured"] is True and preview["preview"] == "WEG-MBF-001" and preview["is_preview"]
    # Preview does not reserve an ID or advance the database counter.
    assert client.get(preview_url, headers=officer).json()["preview"] == "WEG-MBF-001"

    denied = client.patch(f"/api/reference/fraud-types/{category_id}", json={"code": "MBFX"}, headers=officer)
    assert denied.status_code == 403
    payload = {
        "registration_request_id": str(uuid.uuid4()), "date_detected": "2026-10-14",
        "fraud_category_id": category_id, "severity": "Low",
        "brief_description": "Synthetic future type registration", "financial_loss": "0.00",
        "amount_recovered": "0.00", "action": "save",
    }
    saved = client.post("/api/incidents", json=payload, headers=officer)
    assert saved.status_code == 201, saved.text
    assert saved.json()["incident_ref"] == "WEG-MBF-001"
    renamed = client.patch(f"/api/reference/fraud-types/{category_id}", json={"name": "Synthetic Mobile Transfer Fraud"}, headers=admin)
    assert renamed.status_code == 200
    detail = client.get(f"/api/incidents/{saved.json()['id']}", headers=officer).json()
    assert detail["incident_ref"] == "WEG-MBF-001"
    assert client.patch(f"/api/reference/fraud-types/{category_id}", json={"code": "MBFX"}, headers=admin).status_code == 409


def test_business_fraud_type_code_accepts_weg_prefix_without_double_prefixing_ids(client, actors):
    admin = actors["headers"]["admin"]
    officer = actors["headers"]["officer"]
    created = client.post("/api/reference/fraud-types", json={
        "name": "Synthetic Social Engineering Fraud", "code": "weg-xt",
    }, headers=admin)
    assert created.status_code == 201, created.text
    category = created.json()
    # The stored/API code remains the suffix used by the existing allocator.
    assert category["code"] == "XT"
    duplicate_suffix = client.post("/api/reference/fraud-types", json={
        "name": "Synthetic Duplicate Social Engineering", "code": "XT",
    }, headers=admin)
    assert duplicate_suffix.status_code == 409
    invalid = client.post("/api/reference/fraud-types", json={
        "name": "Synthetic Invalid Code", "code": "WEG-SC-ALT",
    }, headers=admin)
    assert invalid.status_code == 422
    preview = client.get(f"/api/reference/fraud-types/{category['id']}/incident-id-preview", headers=officer)
    assert preview.status_code == 200
    assert preview.json()["preview"] == "WEG-XT-001"

    updated = client.patch(f"/api/reference/fraud-types/{category['id']}", json={"code": "WEG-SCR"}, headers=admin)
    assert updated.status_code == 200
    assert updated.json()["code"] == "SCR"


def test_reference_admin_metadata_reports_subtype_count_and_locked_id_code(client, actors):
    admin = actors["headers"]["admin"]
    officer = actors["headers"]["officer"]
    created = client.post("/api/reference/fraud-types", json={
        "name": "Synthetic Reference Admin Summary Type", "code": "SRA",
    }, headers=admin)
    assert created.status_code == 201, created.text
    type_id = created.json()["id"]
    initial = next(item for item in client.get("/api/reference/fraud-types", params={"include_inactive": "true"}, headers=admin).json() if item["id"] == type_id)
    assert initial["subtype_count"] == 0 and initial["code_locked"] is False

    subtype = client.post("/api/reference/fraud-subtypes", json={"fraud_type_id": type_id, "name": "Synthetic Summary Subtype"}, headers=admin)
    assert subtype.status_code == 201, subtype.text
    category = next(item for item in client.get("/api/reference/fraud-types", params={"include_inactive": "true"}, headers=admin).json() if item["id"] == type_id)
    assert category["subtype_count"] == 1

    saved = client.post("/api/incidents", json={
        "registration_request_id": str(uuid.uuid4()), "date_detected": "2026-10-14",
        "fraud_category_id": type_id, "severity": "Low", "brief_description": "Synthetic code lock test",
        "financial_loss": "0.00", "amount_recovered": "0.00", "action": "save",
    }, headers=officer)
    assert saved.status_code == 201, saved.text
    category = next(item for item in client.get("/api/reference/fraud-types", params={"include_inactive": "true"}, headers=admin).json() if item["id"] == type_id)
    assert category["code_locked"] is True


def test_reporting_channels_admin_lifecycle_is_audited_and_legacy_list_stays_compatible(client, actors, db):
    admin = actors["headers"]["admin"]
    officer = actors["headers"]["officer"]
    denied = client.get("/api/reference/channels/manage", headers=officer)
    assert denied.status_code == 403

    added = client.put("/api/reference/channels/manage", json={"values": [
        {"name": "Synthetic Managed Channel", "is_active": True},
    ]}, headers=admin)
    assert added.status_code == 200, added.text
    assert added.json()["values"] == [{"name": "Synthetic Managed Channel", "is_active": True}]
    assert "Synthetic Managed Channel" in client.get("/api/reference/channels", headers=officer).json()

    deactivated = client.put("/api/reference/channels/manage", json={"values": [
        {"name": "Synthetic Managed Channel", "is_active": False},
    ]}, headers=admin)
    assert deactivated.status_code == 200, deactivated.text
    assert deactivated.json()["values"] == [{"name": "Synthetic Managed Channel", "is_active": False}]
    assert "Synthetic Managed Channel" not in client.get("/api/reference/channels", headers=officer).json()

    legacy = client.put("/api/reference/channels", json={"values": ["Synthetic Managed Channel"]}, headers=admin)
    assert legacy.status_code == 200 and legacy.json() == ["Synthetic Managed Channel"]
    managed = client.get("/api/reference/channels/manage", headers=admin)
    assert managed.status_code == 200
    assert managed.json()["values"] == [{"name": "Synthetic Managed Channel", "is_active": True}]

    duplicate = client.put("/api/reference/channels/manage", json={"values": [
        {"name": "Synthetic Duplicate", "is_active": True},
        {"name": " synthetic duplicate ", "is_active": False},
    ]}, headers=admin)
    assert duplicate.status_code == 409
    actions = db.scalars(select(AuditLog.action).where(AuditLog.record_type == "reference")).all()
    assert "REFERENCE_CHANNELS_UPDATED" in actions
