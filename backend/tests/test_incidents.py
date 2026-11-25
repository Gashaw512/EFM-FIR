from datetime import date
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID
import uuid
from sqlalchemy import select

from app.models import AuditLog, Branch, FraudSubtype, FraudType, Incident, IncidentStatus


def _reference_pair(db, category_name="Social Engineering Fraud", type_name="Phishing"):
    category = db.scalar(select(FraudType).where(FraudType.name == category_name))
    subtype = db.scalar(
        select(FraudSubtype).where(FraudSubtype.fraud_type_id == category.id, FraudSubtype.name == type_name)
    )
    if subtype is None:
        subtype = FraudSubtype(fraud_type_id=category.id, name=type_name, is_active=True)
        db.add(subtype)
    if category.code is None:
        category.code = f"T{category.id.hex[:6].upper()}"
    db.commit()
    return category, subtype


def _payload(category, subtype, **overrides):
    return {
        "registration_request_id": str(uuid.uuid4()),
        "date_detected": "2026-10-12",
        "channel": "Mobile Banking",
        "fraud_category_id": str(category.id),
        "fraud_type_id": str(subtype.id) if subtype else None,
        "severity": "High",
        "brief_description": "Synthetic account takeover incident",
        "control_gap_identified": "",
        "financial_loss": "1000.50",
        "amount_recovered": "50.25",
        "currency": "ETB",
        "action": "submit",
        **overrides,
    }


def _create(client, headers, category, subtype, **overrides):
    response = client.post("/api/incidents", json=_payload(category, subtype, **overrides), headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def test_incident_registration_id_validation_references_and_audit(client, actors, db):
    category, subtype = _reference_pair(db)
    headers = actors["headers"]["officer"]

    types = client.get("/api/reference/fraud-subtypes", params={"fraud_type_id": str(category.id)}, headers=headers).json()
    assert len(types) == 1 and types[0]["id"] == str(subtype.id) and types[0]["name"] == subtype.name
    assert client.get("/api/reference/channels", headers=headers).json() == []
    assert client.post("/api/incidents", json={**_payload(category, subtype), "severity": None}, headers=headers).status_code == 422
    assert client.post("/api/incidents", json=_payload(category, subtype, severity="Urgent"), headers=headers).status_code == 422
    assert client.post("/api/incidents", json=_payload(category, subtype, brief_description="   "), headers=headers).status_code == 422
    assert client.post("/api/incidents", json=_payload(category, subtype, amount_recovered="1000.51"), headers=headers).status_code == 422

    other_category = db.scalar(select(FraudType).where(FraudType.name == "Card Linkage Change"))
    assert client.post("/api/incidents", json=_payload(other_category, subtype), headers=headers).status_code == 422

    incident = _create(client, headers, category, subtype)
    assert incident["incident_ref"].startswith(f"WEG-{category.code}-")
    assert incident["registered_by_user_id"] == str(actors["users"]["officer"].id)
    assert incident["date_detected"] == "2026-10-12"
    assert incident["fraud_category"] == category.name and incident["fraud_type"] == subtype.name
    assert incident["severity"] == "High" and incident["control_gap_identified"] is None
    assert incident["financial_loss"] == "1000.50"
    assert incident["amount_recovered"] == "50.25" and incident["net_loss"] == "950.25"
    assert incident["amount_involved"] is None
    assert incident["currency"] == "ETB" and incident["status"] == "Submitted"
    assert incident["registered_by"] == actors["users"]["officer"].full_name
    assert incident["is_confirmed_fraud"] is False
    assert incident["status_history"][-1]["to_status"] == "Submitted"
    assert client.get("/api/reference/channels", headers=headers).json() == ["Mobile Banking"]

    audit = db.scalar(select(AuditLog).where(AuditLog.action == "INCIDENT_CREATED"))
    assert audit and audit.user_id == actors["users"]["officer"].id
    assert audit.record_ref == incident["incident_ref"]


def test_optional_amounts_remain_null_and_do_not_block_submission(client, actors, db):
    category, subtype = _reference_pair(db)
    headers = actors["headers"]["officer"]
    draft = _create(client, headers, category, subtype, action="save", amount_involved=None, amount_recovered=None)

    assert draft["amount_involved"] is None
    assert draft["amount_recovered"] is None
    assert draft["net_loss"] is None

    submitted = client.post(f"/api/incidents/{draft['id']}/submit", headers=headers)
    assert submitted.status_code == 200, submitted.text
    assert submitted.json()["status"] == "Submitted"
    assert submitted.json()["amount_involved"] is None
    assert submitted.json()["amount_recovered"] is None
    assert submitted.json()["net_loss"] is None


def test_registration_requires_configured_incident_type_code_but_allows_missing_subtype(client, actors, db):
    category = db.scalar(select(FraudType).where(FraudType.name == "Card Linkage Change"))
    category.code = None
    category.next_incident_sequence = 1
    db.commit()
    headers = actors["headers"]["officer"]
    unconfigured = client.post("/api/incidents", json={
        **_payload(category, None), "registration_request_id": str(uuid.uuid4()),
    }, headers=headers)
    assert unconfigured.status_code == 422
    category.code = f"T{category.id.hex[:6].upper()}"
    db.commit()
    response = client.post("/api/incidents", json={
        "registration_request_id": str(uuid.uuid4()),
        "date_detected": "2026-10-13",
        "fraud_category_id": str(category.id),
        "severity": "Medium",
        "brief_description": "Synthetic incident before subtype reference setup",
        "financial_loss": "0.00",
        "amount_recovered": "0.00",
        "action": "save",
    }, headers=headers)
    assert response.status_code == 201, response.text
    assert response.json()["fraud_type"] is None
    assert response.json()["channel"] is None


def test_incident_id_sequence_is_independent_unbounded_and_retry_safe(client, actors, db):
    category, subtype = _reference_pair(db)
    category.next_incident_sequence = 1000
    db.commit()
    payload = _payload(category, subtype)
    response = client.post("/api/incidents", json=payload, headers=actors["headers"]["officer"])
    assert response.status_code == 201, response.text
    first = response.json()
    assert first["incident_ref"] == f"WEG-{category.code}-1000"
    retry = client.post("/api/incidents", json=payload, headers=actors["headers"]["officer"])
    assert retry.status_code == 201 and retry.json()["id"] == first["id"]
    changed = {**payload, "brief_description": "Changed body with reused request id"}
    assert client.post("/api/incidents", json=changed, headers=actors["headers"]["officer"]).status_code == 409

    other_category, other_subtype = _reference_pair(db, "DR from No DR", "Synthetic Other Type")
    other_start = other_category.next_incident_sequence
    other = _create(client, actors["headers"]["officer"], other_category, other_subtype)
    assert other["incident_ref"] == f"WEG-{other_category.code}-{other_start:03d}"


def test_concurrent_incident_creation_uses_unique_per_type_sequences(client, actors, db):
    category, subtype = _reference_pair(db, "Over Withdrawal Txn", "Synthetic Concurrent Type")
    start = category.next_incident_sequence
    headers = actors["headers"]["officer"]
    payloads = [_payload(category, subtype, registration_request_id=str(uuid.uuid4()),
                         brief_description=f"Synthetic concurrent incident {i}") for i in range(8)]
    with ThreadPoolExecutor(max_workers=8) as pool:
        responses = list(pool.map(lambda body: client.post("/api/incidents", json=body, headers=headers), payloads))
    assert all(item.status_code == 201 for item in responses), [item.text for item in responses]
    refs = {item.json()["incident_ref"] for item in responses}
    assert len(refs) == 8
    assert refs == {f"WEG-{category.code}-{n:03d}" for n in range(start, start + 8)}


def test_responsible_branch_and_clari5_alert_id_are_optional_searchable_and_editable(client, actors, db):
    category, subtype = _reference_pair(db)
    payload = _payload(category, subtype, external_reference="CLARI5-SYNTH-ALERT-401")
    saved = _create(client, actors["headers"]["officer"], category, subtype, **{
        "registration_request_id": payload["registration_request_id"],
        "external_reference": payload["external_reference"],
        "branch_id": None,
    })
    assert saved["responsible_branch"] is None and saved["external_reference"] == "CLARI5-SYNTH-ALERT-401"
    found = client.get("/api/incidents", params={"search": "CLARI5-SYNTH-ALERT-401"}, headers=actors["headers"]["officer"]).json()
    assert found["total"] == 1 and found["items"][0]["incident_ref"] == saved["incident_ref"]
    branch = Branch(name="Synthetic Responsible Branch", code="SYN-RB-401")
    db.add(branch); db.commit()
    updated = client.patch(f"/api/incidents/{saved['id']}", json={"branch_id": str(branch.id), "external_reference": "CLARI5-SYNTH-ALERT-402"}, headers=actors["headers"]["supervisor"])
    assert updated.status_code == 200 and updated.json()["responsible_branch"] == branch.name
    assert updated.json()["external_reference"] == "CLARI5-SYNTH-ALERT-402"
    _create(client, actors["headers"]["officer"], category, subtype, brief_description="Synthetic no branch incident")
    without_branch = client.get("/api/incidents", params={"branch_unassigned": "true"}, headers=actors["headers"]["officer"]).json()
    assert without_branch["total"] == 1 and without_branch["items"][0]["responsible_branch"] is None


def test_registering_officer_can_submit_saved_draft_and_submission_is_audited(client, actors, db):
    category, subtype = _reference_pair(db)
    saved = _create(client, actors["headers"]["officer"], category, subtype, action="save")
    submitted = client.post(f"/api/incidents/{saved['id']}/submit", headers=actors["headers"]["officer"])
    assert submitted.status_code == 200 and submitted.json()["status"] == "Submitted"
    audit = db.scalar(select(AuditLog).where(AuditLog.action == "INCIDENT_SUBMITTED"))
    assert audit is not None and audit.user_id == actors["users"]["officer"].id


def test_incident_registry_filters_pagination_sorting_and_details(client, actors, db):
    category, subtype = _reference_pair(db)
    other_category, other_subtype = _reference_pair(db, "Card Linkage Change", "SIM Swap")
    headers = actors["headers"]["officer"]
    first = _create(client, headers, category, subtype, date_detected="2026-10-10", severity="Low", financial_loss="300",
                    brief_description="Synthetic first incident")
    second = _create(client, headers, category, subtype, date_detected="2026-10-11", severity="Critical", financial_loss="900",
                     brief_description="Synthetic second incident", channel="Branch Visit")
    _create(client, headers, other_category, other_subtype, date_detected="2026-10-12", severity="Medium", financial_loss="500",
            brief_description="Synthetic third incident")

    result = client.get("/api/incidents", params={"search": "second incident", "page": 1, "page_size": 1}, headers=headers).json()
    assert result["total"] == 1 and len(result["items"]) == 1
    assert result["items"][0]["incident_ref"] == second["incident_ref"]

    filtered = client.get(
        "/api/incidents",
        params={"date_from": "2026-10-11", "date_to": "2026-10-11", "category_id": str(category.id),
                "type_id": str(subtype.id), "severity": "Critical"},
        headers=headers,
    ).json()
    assert filtered["total"] == 1 and filtered["items"][0]["incident_ref"] == second["incident_ref"]

    branch = Branch(name="Synthetic Filter Branch", code="SYN-FILTER-01")
    db.add(branch)
    db.flush()
    db.get(Incident, UUID(second["id"])).branch_id = branch.id
    db.commit()
    by_channel = client.get("/api/incidents", params={"channel": "Branch Visit"}, headers=headers).json()
    assert by_channel["total"] == 1 and by_channel["items"][0]["incident_ref"] == second["incident_ref"]
    by_branch = client.get("/api/incidents", params={"branch_id": str(branch.id)}, headers=headers).json()
    assert by_branch["total"] == 1 and by_branch["items"][0]["incident_ref"] == second["incident_ref"]
    assert client.get("/api/incidents", params={"date_from": "2026-10-12", "date_to": "2026-10-11"}, headers=headers).status_code == 422

    status_id = db.scalar(select(IncidentStatus.id).where(IncidentStatus.name == "Submitted"))
    by_status = client.get("/api/incidents", params={"status_id": str(status_id)}, headers=headers).json()
    assert by_status["total"] == 3
    page = client.get(
        "/api/incidents", params={"page": 1, "page_size": 1, "sort_by": "financial_loss", "sort_order": "desc"},
        headers=headers,
    ).json()
    assert page["items"][0]["incident_ref"] == second["incident_ref"]
    assert client.get("/api/incidents", params={"page_size": 1000}, headers=headers).status_code == 422

    detail = client.get(f"/api/incidents/{first['id']}", headers=headers).json()
    assert detail["view_scope"] == "full"
    assert detail["incident_date"] == date(2026, 10, 10).isoformat()
    assert detail["status_history"][0]["from_status"] is None
    assert detail["registered_by"] == actors["users"]["officer"].full_name
    assert detail["imported_from_excel"] is False
    assert detail["import_batch_id"] is None and detail["import_source_row"] is None
    assert detail["import_missing_fields"] == [] and detail["import_outcome"] is None


def test_incident_details_keep_branch_history_and_masked_relationships(client, actors, db):
    category, subtype = _reference_pair(db)
    officer = actors["headers"]["officer"]
    branch = Branch(name="Synthetic Details Branch", code="SYN-DETAILS")
    db.add(branch)
    db.commit()

    assigned = _create(client, officer, category, subtype, branch_id=str(branch.id),
                       amount_involved="2500.75", detailed_description="Synthetic historical narrative",
                       external_reference="CLARI5-SYNTH-DETAIL-01")
    entity = client.post("/api/entities", headers=officer, json={
        "entity_type": "Individual", "full_name": "Synthetic Details Entity",
        "identification_reference": "SYN-DETAIL-ENTITY-01", "incident_id": assigned["id"],
        "source": "Synthetic incident report",
    })
    assert entity.status_code == 201, entity.text
    victim = client.post("/api/victims", headers=officer, json={
        "full_name": "Synthetic Details Victim", "customer_reference": "SYN-DETAIL-VICTIM-01",
        "incident_id": assigned["id"],
    })
    assert victim.status_code == 201, victim.text
    indicator = client.post("/api/indicators", headers=officer, json={
        "indicator_type": "Bank Account", "value": "SYNTHETIC-DETAIL-ACCOUNT-01",
        "incident_ids": [assigned["id"]],
    })
    assert indicator.status_code == 201, indicator.text

    detail = client.get(f"/api/incidents/{assigned['id']}", headers=officer)
    assert detail.status_code == 200, detail.text
    body = detail.json()
    assert body["responsible_branch"] == branch.name
    assert body["external_reference"] == "CLARI5-SYNTH-DETAIL-01"
    assert body["amount_involved"] == "2500.75"
    assert body["detailed_description"] == "Synthetic historical narrative"
    assert body["status_history"] and body["status_history"][0]["to_status"] == "Submitted"
    assert len(body["associated_entities"]) == 1
    assert len(body["associated_victims"]) == 1 and body["associated_victims"][0]["full_name"] == "[restricted]"
    assert len(body["associated_indicators"]) == 1 and body["associated_indicators"][0]["value"] == "[restricted]"

    unassigned = _create(client, officer, category, subtype, branch_id=None, external_reference=None,
                         channel=None, control_gap_identified=None)
    empty_detail = client.get(f"/api/incidents/{unassigned['id']}", headers=officer)
    assert empty_detail.status_code == 200, empty_detail.text
    empty_body = empty_detail.json()
    assert empty_body["responsible_branch"] is None and empty_body["branch_id"] is None
    assert empty_body["external_reference"] is None and empty_body["channel"] is None
    assert empty_body["control_gap_identified"] is None and empty_body["detailed_description"] is None
    assert empty_body["amount_involved"] is None
    assert empty_body["associated_victims"] == [] and empty_body["associated_entities"] == []
    assert empty_body["associated_indicators"] == [] and empty_body["status_history"]
    assert empty_body["imported_from_excel"] is False
    assert empty_body["import_batch_id"] is None and empty_body["import_source_row"] is None
    assert empty_body["import_missing_fields"] == [] and empty_body["import_outcome"] is None


def test_incident_updates_status_confirmation_and_audit_permissions(client, actors, db):
    category, subtype = _reference_pair(db)
    incident = _create(client, actors["headers"]["officer"], category, subtype, action="save")
    assert incident["status"] == "Draft"
    incident_id = incident["id"]

    assert client.patch(f"/api/incidents/{incident_id}", json={"control_gap_identified": "Dual control was not applied"},
                        headers=actors["headers"]["supervisor"]).status_code == 200
    currency_only = client.patch(f"/api/incidents/{incident_id}", json={"currency": "USD"},
                                 headers=actors["headers"]["supervisor"])
    assert currency_only.status_code == 422
    partial_currency_change = client.patch(
        f"/api/incidents/{incident_id}",
        json={"financial_loss": "800.00", "amount_recovered": "200.00", "currency": "USD"},
        headers=actors["headers"]["supervisor"],
    )
    assert partial_currency_change.status_code == 422
    updated = client.patch(
        f"/api/incidents/{incident_id}",
        json={"financial_loss": "800.00", "amount_recovered": "200.00", "amount_involved": "900.00",
              "detailed_description": "Synthetic update narrative", "currency": "USD"},
        headers=actors["headers"]["supervisor"],
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["net_loss"] == "600.00" and updated.json()["currency"] == "USD"
    assert updated.json()["amount_involved"] == "900.00"
    assert updated.json()["detailed_description"] == "Synthetic update narrative"
    assert updated.json()["control_gap_identified"] == "Dual control was not applied"

    review_status = db.scalar(select(IncidentStatus).where(IncidentStatus.name == "Under Review"))
    submitted = db.scalar(select(IncidentStatus).where(IncidentStatus.name == "Submitted"))
    invalid_jump = client.post(
        f"/api/incidents/{incident_id}/status", json={"status_id": str(review_status.id), "reason": "Skip submission"},
        headers=actors["headers"]["manager"],
    )
    assert invalid_jump.status_code == 422
    reviewer_submit_bypass = client.post(
        f"/api/incidents/{incident_id}/status", json={"status_id": str(submitted.id), "reason": "Submitted for review"},
        headers=actors["headers"]["manager"],
    )
    assert reviewer_submit_bypass.status_code == 422
    assert client.post(f"/api/incidents/{incident_id}/submit", headers=actors["headers"]["manager"]).status_code == 403
    submitted_result = client.post(f"/api/incidents/{incident_id}/submit", headers=actors["headers"]["officer"])
    assert submitted_result.status_code == 200, submitted_result.text
    assert submitted_result.json()["status"] == "Submitted"
    blank_reason = client.post(
        f"/api/incidents/{incident_id}/status",
        json={"status_id": str(review_status.id), "reason": "   "},
        headers=actors["headers"]["manager"],
    )
    assert blank_reason.status_code == 422
    status_change = client.post(
        f"/api/incidents/{incident_id}/status", json={"status_id": str(review_status.id), "reason": "Review started"},
        headers=actors["headers"]["manager"],
    )
    assert status_change.status_code == 200, status_change.text
    assert status_change.json()["status"] == "Under Review"
    assert status_change.json()["status_history"][-1]["changed_by"] == actors["users"]["manager"].full_name

    confirm = client.post(
        f"/api/incidents/{incident_id}/confirmation",
        json={"is_confirmed_fraud": True, "reason": "Evidence reviewed and confirmed"},
        headers=actors["headers"]["supervisor"],
    )
    assert confirm.status_code == 200 and confirm.json()["is_confirmed_fraud"] is True
    reverse = client.post(
        f"/api/incidents/{incident_id}/confirmation",
        json={"is_confirmed_fraud": False, "reason": "New evidence reverses prior decision"},
        headers=actors["headers"]["manager"],
    )
    assert reverse.status_code == 200 and reverse.json()["is_confirmed_fraud"] is False

    assert client.patch(f"/api/incidents/{incident_id}", json={"brief_description": "No"},
                        headers=actors["headers"]["manager"]).status_code == 403
    assert client.post(f"/api/incidents/{incident_id}/confirmation",
                       json={"is_confirmed_fraud": True, "reason": "Not allowed"},
                       headers=actors["headers"]["officer"]).status_code == 403
    assert client.post(f"/api/incidents/{incident_id}/status",
                       json={"status_id": str(review_status.id), "reason": "Not allowed"},
                       headers=actors["headers"]["admin"]).status_code == 403

    update_audit = db.scalar(select(AuditLog).where(AuditLog.action == "INCIDENT_UPDATED"))
    assert update_audit and update_audit.user_id == actors["users"]["supervisor"].id
    assert "control_gap_identified" in update_audit.previous_value["changed_fields"]
    status_audit = db.scalar(select(AuditLog).where(AuditLog.action == "INCIDENT_STATUS_CHANGED"))
    assert status_audit and status_audit.user_id == actors["users"]["manager"].id
    confirmation_audits = db.scalars(select(AuditLog).where(AuditLog.action == "INCIDENT_CONFIRMATION_CHANGED")).all()
    assert len(confirmation_audits) == 2
    assert {entry.user_id for entry in confirmation_audits} == {
        actors["users"]["manager"].id, actors["users"]["supervisor"].id,
    }
    assert all(entry.occurred_at and entry.details for entry in confirmation_audits)
    db.refresh(db.scalar(select(Incident).where(Incident.id == incident_id)))


def test_incident_lifecycle_end_to_end(client, actors, db):
    category, subtype = _reference_pair(db)
    officer = actors["headers"]["officer"]
    manager = actors["headers"]["manager"]
    supervisor = actors["headers"]["supervisor"]
    saved = _create(client, officer, category, subtype, action="save", financial_loss="0.00", amount_recovered="0.00")
    assert saved["incident_ref"] and saved["registered_by"] == actors["users"]["officer"].full_name
    assert saved["registered_by_user_id"] == str(actors["users"]["officer"].id)
    assert client.post(f"/api/incidents/{saved['id']}/submit", headers=officer).json()["status"] == "Submitted"

    def status(name: str):
        status_id = db.scalar(select(IncidentStatus.id).where(IncidentStatus.name == name))
        response = client.post(f"/api/incidents/{saved['id']}/status", json={"status_id": str(status_id), "reason": f"Synthetic transition to {name}"}, headers=manager)
        assert response.status_code == 200, response.text
        return response.json()

    assert status("Under Review")["status"] == "Under Review"
    updated = client.patch(f"/api/incidents/{saved['id']}", json={"financial_loss": "100.00", "amount_recovered": "25.00"}, headers=supervisor)
    assert updated.status_code == 200 and updated.json()["net_loss"] == "75.00"
    confirmed = client.post(f"/api/incidents/{saved['id']}/confirmation", json={"is_confirmed_fraud": True, "reason": "Synthetic evidence reviewed"}, headers=manager)
    assert confirmed.status_code == 200 and confirmed.json()["is_confirmed_fraud"] is True
    assert status("Under Investigation")["status"] == "Under Investigation"
    assert status("Pending Approval")["status"] == "Pending Approval"
    assert status("Closed")["status"] == "Closed"
    reversed_confirmation = client.post(f"/api/incidents/{saved['id']}/confirmation", json={"is_confirmed_fraud": False, "reason": "Synthetic review reversal"}, headers=manager)
    assert reversed_confirmation.status_code == 200 and reversed_confirmation.json()["is_confirmed_fraud"] is False

    detail = client.get(f"/api/incidents/{saved['id']}", headers=manager).json()
    assert detail["status"] == "Closed" and detail["net_loss"] == "75.00" and len(detail["status_history"]) == 6
    dashboard = client.get("/api/dashboard/summary", params={"start_date": "2026-10-12", "end_date": "2026-10-12"}, headers=manager).json()
    assert dashboard["total_incidents"] == 1 and dashboard["closed_incidents"] == 1 and dashboard["confirmed_incidents"] == 0
    assert dashboard["financial_totals_by_currency"][0]["outstanding_loss"] == "75.00"
    queues = client.get("/api/dashboard/work-queues", params={"start_date": "2026-10-12", "end_date": "2026-10-12"}, headers=manager).json()
    assert [item["incident_ref"] for item in queues["high_critical"]] == [saved["incident_ref"]]
    assert queues["awaiting_review"] == [] and queues["requiring_follow_up"] == []
    registry = client.get("/api/incidents", params={"search": saved["incident_ref"]}, headers=manager).json()
    assert registry["total"] == 1 and registry["items"][0]["status"] == "Closed"
    export = client.get("/api/reports/incidents.csv", headers=manager)
    assert export.status_code == 200 and saved["incident_ref"] in export.text
    actions = set(db.scalars(select(AuditLog.action)).all())
    assert {"INCIDENT_CREATED", "INCIDENT_SUBMITTED", "INCIDENT_UPDATED", "INCIDENT_STATUS_CHANGED", "INCIDENT_CONFIRMATION_CHANGED", "INCIDENT_REGISTER_EXPORTED"}.issubset(actions)


def test_system_administrator_has_redacted_oversight_only(client, actors, db):
    category, subtype = _reference_pair(db)
    incident = _create(client, actors["headers"]["officer"], category, subtype)
    model = db.scalar(select(Incident).where(Incident.id == incident["id"]))
    model.transaction_reference = "SYNTHETIC-TRANSACTION-REF"
    model.detailed_description = "Sensitive internal narrative"
    db.commit()

    headers = actors["headers"]["admin"]
    assert client.get("/api/dashboard/summary", headers=headers).status_code == 200
    listed = client.get("/api/incidents", headers=headers).json()
    assert listed["total"] == 1 and listed["items"][0]["incident_ref"] == incident["incident_ref"]
    detail = client.get(f"/api/incidents/{incident['id']}", headers=headers).json()
    assert detail["view_scope"] == "oversight"
    assert detail["transaction_reference"] is None and detail["detailed_description"] is None
    assert detail["status_history"] == []
    assert client.post("/api/incidents", json=_payload(category, subtype), headers=headers).status_code == 403
    assert client.patch(f"/api/incidents/{incident['id']}", json={"control_gap_identified": "x"}, headers=headers).status_code == 403
    assert client.post(f"/api/incidents/{incident['id']}/confirmation",
                       json={"is_confirmed_fraud": True, "reason": "Not allowed"}, headers=headers).status_code == 403
    status_id = db.scalar(select(IncidentStatus.id).where(IncidentStatus.name == "Under Review"))
    assert client.post(f"/api/incidents/{incident['id']}/status",
                       json={"status_id": str(status_id), "reason": "Not allowed"}, headers=headers).status_code == 403
