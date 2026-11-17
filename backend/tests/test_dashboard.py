from datetime import date

from sqlalchemy import select

from app.models import FinancialImpact, FraudType, Incident, IncidentStatus
from tests.conftest import add_incident


def _seed(db, user):
    add_incident(db, user, ref="T-1", when=date(2026, 1, 10), fraud_type="Card Linkage Change", status="Submitted",
                 source="Customer Reported", exposure="1000.50", loss="800.25", recovered="100.00", severity="High")
    add_incident(db, user, ref="T-2", when=date(2026, 1, 20), fraud_type="Card Linkage Change", status="Under Review",
                 source="Customer Reported", exposure="2000", loss="500", recovered="500", confirmed=True, severity="Critical")
    add_incident(db, user, ref="T-3", when=date(2026, 2, 5), fraud_type="Social Engineering Fraud", status="Under Investigation",
                 source="Branch Reported", exposure="300", loss="300", recovered="0", confirmed=True, severity="Medium")
    add_incident(db, user, ref="T-4", when=date(2026, 3, 1), fraud_type="DR from No DR", status="Closed",
                 exposure="50", loss="0", recovered="0", severity="Low")
    add_incident(db, user, ref="T-5", when=date(2026, 3, 15), fraud_type="DR from No DR", status="Draft",
                 source="Internal Audit", exposure="10", loss="10", recovered="5", severity="High")


def test_empty_database_returns_zeros_and_empty_lists(client, actors):
    h = actors["headers"]["officer"]
    s = client.get("/api/dashboard/summary", headers=h).json()
    assert s["total_incidents"] == 0 and s["financial_totals_by_currency"] == []
    c = client.get("/api/dashboard/charts", headers=h).json()
    assert c == {"monthly": [], "by_fraud_type": [], "by_severity": [], "by_status": [], "by_source": [],
                 "by_fraud_subtype": [], "by_channel": [], "by_branch": [], "monthly_financial_loss_by_currency": [],
                 "monthly_recovery_by_currency": []}
    r = client.get("/api/dashboard/recent-incidents", headers=h).json()
    assert r["items"] == [] and r["total"] == 0


def test_summary_calculations(client, actors, db):
    _seed(db, actors["users"]["officer"])
    s = client.get("/api/dashboard/summary", headers=actors["headers"]["manager"]).json()
    assert s["total_incidents"] == 5
    assert s["submitted_incidents"] == 1
    assert s["under_review_incidents"] == 1
    assert s["under_investigation_incidents"] == 1
    assert s["closed_incidents"] == 1
    assert s["confirmed_incidents"] == 2
    assert s["new_incidents"] == 1 and s["open_incidents"] == 4
    assert s["pending_approval_incidents"] == 0 and s["rejected_incidents"] == 0
    assert s["high_critical_incidents"] == 3 and s["awaiting_review_incidents"] == 1
    assert s["financial_totals_by_currency"] == [{
        "currency": "ETB", "total_financial_exposure": "3360.50", "financial_loss": "1610.25",
        "amount_recovered": "605.00", "outstanding_loss": "1005.25", "recovery_rate": "37.57",
    }]


def test_summary_filters(client, actors, db):
    _seed(db, actors["users"]["officer"])
    h = actors["headers"]["manager"]
    s = client.get("/api/dashboard/summary", params={"start_date": "2026-01-01", "end_date": "2026-01-31"}, headers=h).json()
    assert s["total_incidents"] == 2 and s["financial_totals_by_currency"][0]["total_financial_exposure"] == "3000.50" and s["confirmed_incidents"] == 1
    ft = db.scalar(select(FraudType.id).where(FraudType.name == "DR from No DR"))
    s = client.get("/api/dashboard/summary", params={"fraud_type_id": str(ft)}, headers=h).json()
    assert s["total_incidents"] == 2 and s["closed_incidents"] == 1 and s["financial_totals_by_currency"][0]["total_financial_exposure"] == "60.00"
    st = db.scalar(select(IncidentStatus.id).where(IncidentStatus.name == "Closed"))
    s = client.get("/api/dashboard/summary", params={"status_id": str(st), "fraud_type_id": str(ft)}, headers=h).json()
    assert s["total_incidents"] == 1
    bad = client.get("/api/dashboard/summary", params={"start_date": "2026-05-01", "end_date": "2026-01-01"}, headers=h)
    assert bad.status_code == 422


def test_dashboard_keeps_financial_totals_separate_by_currency(client, actors, db):
    user = actors["users"]["officer"]
    add_incident(db, user, ref="CUR-ETB", when=date(2026, 4, 1), fraud_type="Card Linkage Change", status="Submitted",
                 exposure="150", loss="100", recovered="25")
    usd_incident = add_incident(db, user, ref="CUR-USD", when=date(2026, 4, 2), fraud_type="Card Linkage Change", status="Submitted",
                                exposure="75", loss="50", recovered="10")
    usd_financial = db.scalar(select(FinancialImpact).where(FinancialImpact.incident_id == usd_incident.id))
    usd_financial.currency = "USD"
    db.commit()

    response = client.get("/api/dashboard/summary", headers=actors["headers"]["manager"])
    assert response.status_code == 200
    assert response.json()["financial_totals_by_currency"] == [
        {"currency": "ETB", "total_financial_exposure": "150.00", "financial_loss": "100.00",
         "amount_recovered": "25.00", "outstanding_loss": "75.00", "recovery_rate": "25.00"},
        {"currency": "USD", "total_financial_exposure": "75.00", "financial_loss": "50.00",
         "amount_recovered": "10.00", "outstanding_loss": "40.00", "recovery_rate": "20.00"},
    ]
    charts = client.get("/api/dashboard/charts", headers=actors["headers"]["manager"])
    assert charts.status_code == 200
    assert charts.json()["monthly_recovery_by_currency"] == [
        {"month": "2026-04", "currency": "ETB", "amount_recovered": "25.00"},
        {"month": "2026-04", "currency": "USD", "amount_recovered": "10.00"},
    ]


def test_chart_data(client, actors, db):
    _seed(db, actors["users"]["officer"])
    c = client.get("/api/dashboard/charts", headers=actors["headers"]["supervisor"]).json()
    assert c["monthly"] == [{"label": "2026-01", "count": 2}, {"label": "2026-02", "count": 1}, {"label": "2026-03", "count": 2}]
    types = {p["label"]: p["count"] for p in c["by_fraud_type"]}
    assert types == {"Card Linkage Change": 2, "DR from No DR": 2, "Social Engineering Fraud": 1}
    assert {p["label"]: p["count"] for p in c["by_status"]} == {
        "Submitted": 1, "Under Review": 1, "Under Investigation": 1, "Closed": 1, "Draft": 1}
    assert {p["label"]: p["count"] for p in c["by_severity"]} == {
        "Critical": 1, "High": 2, "Low": 1, "Medium": 1}
    assert {p["label"]: p["count"] for p in c["by_source"]} == {
        "Customer Reported": 2, "Branch Reported": 1, "Internal Audit": 1, "Not specified": 1}
    assert c["by_branch"] == [{"label": "Not specified", "count": 5}]
    assert c["monthly_financial_loss_by_currency"][0] == {"month": "2026-01", "currency": "ETB", "financial_loss": "1300.25"}
    assert c["monthly_recovery_by_currency"][0] == {"month": "2026-01", "currency": "ETB", "amount_recovered": "600.00"}


def test_missing_responsible_branch_is_counted_and_filterable(client, actors, db):
    user = actors["users"]["officer"]
    add_incident(db, user, ref="BR-NONE-1", when=date(2026, 5, 1), fraud_type="Card Linkage Change", status="Submitted")
    branch = add_incident(db, user, ref="BR-SET-1", when=date(2026, 5, 2), fraud_type="Card Linkage Change", status="Submitted")
    from app.models import Branch
    assigned_branch = Branch(name="Synthetic Dashboard Branch", code="SYN-DASH-BR")
    db.add(assigned_branch)
    db.flush()
    branch.branch_id = assigned_branch.id
    db.commit()

    headers = actors["headers"]["manager"]
    all_summary = client.get("/api/dashboard/summary", headers=headers).json()
    assert all_summary["total_incidents"] == 2
    assert all_summary["affected_branches"] == 1
    chart = client.get("/api/dashboard/charts", headers=headers).json()
    assert {point["label"]: point["count"] for point in chart["by_branch"]} == {
        "Not specified": 1, "Synthetic Dashboard Branch": 1,
    }
    missing = client.get("/api/dashboard/summary", params={"branch_unassigned": "true"}, headers=headers).json()
    assert missing["total_incidents"] == 1 and missing["affected_branches"] == 0


def test_recent_incidents_fields_ordering_and_pagination(client, actors, db):
    _seed(db, actors["users"]["officer"])
    h = actors["headers"]["readonly"]
    page1 = client.get("/api/dashboard/recent-incidents", params={"page": 1, "page_size": 2}, headers=h).json()
    assert page1["total"] == 5 and len(page1["items"]) == 2
    assert [i["incident_ref"] for i in page1["items"]] == ["T-5", "T-4"]  # most recently registered first
    item = page1["items"][0]
    assert set(item) == {"id", "incident_ref", "date_detected", "fraud_type", "brief_description", "financial_loss",
                         "currency", "status", "registered_by"}
    assert item["registered_by"] == "Officer" and item["status"] == "Draft" and item["financial_loss"] == "10.00"
    page3 = client.get("/api/dashboard/recent-incidents", params={"page": 3, "page_size": 2}, headers=h).json()
    assert [i["incident_ref"] for i in page3["items"]] == ["T-1"]
    assert client.get("/api/dashboard/recent-incidents", params={"page_size": 1000}, headers=h).status_code == 422


def test_reference_lists_come_from_database(client, actors):
    h = actors["headers"]["officer"]
    types = [t["name"] for t in client.get("/api/reference/fraud-types", headers=h).json()]
    assert len(types) == 8 and "Suspicious CHD Reversal" in types
    statuses = [s["name"] for s in client.get("/api/reference/statuses", headers=h).json()]
    assert statuses[0] == "Draft" and "Reopened" in statuses
