from datetime import date

from sqlalchemy import select

from app.models import FraudType, IncidentStatus
from tests.conftest import add_incident


def _seed(db, user):
    add_incident(db, user, ref="T-1", when=date(2026, 1, 10), fraud_type="Card Linkage Change", status="Submitted",
                 source="Customer Reported", exposure="1000.50", loss="800.25", recovered="100.00")
    add_incident(db, user, ref="T-2", when=date(2026, 1, 20), fraud_type="Card Linkage Change", status="Under Review",
                 source="Customer Reported", exposure="2000", loss="500", recovered="500", confirmed=True)
    add_incident(db, user, ref="T-3", when=date(2026, 2, 5), fraud_type="Social Engineering Fraud", status="Under Investigation",
                 source="Branch Reported", exposure="300", loss="300", recovered="0", confirmed=True)
    add_incident(db, user, ref="T-4", when=date(2026, 3, 1), fraud_type="DR from No DR", status="Closed",
                 exposure="50", loss="0", recovered="0")
    add_incident(db, user, ref="T-5", when=date(2026, 3, 15), fraud_type="DR from No DR", status="Draft",
                 source="Internal Audit", exposure="10", loss="10", recovered="5")


def test_empty_database_returns_zeros_and_empty_lists(client, actors):
    h = actors["headers"]["officer"]
    s = client.get("/api/dashboard/summary", headers=h).json()
    assert all(v == 0 for v in s.values()), s
    c = client.get("/api/dashboard/charts", headers=h).json()
    assert c == {"monthly": [], "by_fraud_type": [], "by_status": [], "by_source": []}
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
    assert s["total_financial_exposure"] == 3360.50
    assert s["actual_financial_loss"] == 1610.25
    assert s["recovered_amount"] == 605.00


def test_summary_filters(client, actors, db):
    _seed(db, actors["users"]["officer"])
    h = actors["headers"]["manager"]
    s = client.get("/api/dashboard/summary", params={"start_date": "2026-01-01", "end_date": "2026-01-31"}, headers=h).json()
    assert s["total_incidents"] == 2 and s["total_financial_exposure"] == 3000.50 and s["confirmed_incidents"] == 1
    ft = db.scalar(select(FraudType.id).where(FraudType.name == "DR from No DR"))
    s = client.get("/api/dashboard/summary", params={"fraud_type_id": str(ft)}, headers=h).json()
    assert s["total_incidents"] == 2 and s["closed_incidents"] == 1 and s["total_financial_exposure"] == 60
    st = db.scalar(select(IncidentStatus.id).where(IncidentStatus.name == "Closed"))
    s = client.get("/api/dashboard/summary", params={"status_id": str(st), "fraud_type_id": str(ft)}, headers=h).json()
    assert s["total_incidents"] == 1
    bad = client.get("/api/dashboard/summary", params={"start_date": "2026-05-01", "end_date": "2026-01-01"}, headers=h)
    assert bad.status_code == 422


def test_chart_data(client, actors, db):
    _seed(db, actors["users"]["officer"])
    c = client.get("/api/dashboard/charts", headers=actors["headers"]["supervisor"]).json()
    assert c["monthly"] == [{"label": "2026-01", "count": 2}, {"label": "2026-02", "count": 1}, {"label": "2026-03", "count": 2}]
    types = {p["label"]: p["count"] for p in c["by_fraud_type"]}
    assert types == {"Card Linkage Change": 2, "DR from No DR": 2, "Social Engineering Fraud": 1}
    assert {p["label"]: p["count"] for p in c["by_status"]} == {
        "Submitted": 1, "Under Review": 1, "Under Investigation": 1, "Closed": 1, "Draft": 1}
    assert {p["label"]: p["count"] for p in c["by_source"]} == {
        "Customer Reported": 2, "Branch Reported": 1, "Internal Audit": 1, "Not specified": 1}


def test_recent_incidents_fields_ordering_and_pagination(client, actors, db):
    _seed(db, actors["users"]["officer"])
    h = actors["headers"]["readonly"]
    page1 = client.get("/api/dashboard/recent-incidents", params={"page": 1, "page_size": 2}, headers=h).json()
    assert page1["total"] == 5 and len(page1["items"]) == 2
    assert [i["incident_ref"] for i in page1["items"]] == ["T-5", "T-4"]  # most recently registered first
    item = page1["items"][0]
    assert set(item) == {"id", "incident_ref", "incident_date", "fraud_type", "brief_description", "total_exposure",
                         "currency", "status", "registered_by"}
    assert item["registered_by"] == "Officer" and item["status"] == "Draft" and item["total_exposure"] == 10
    page3 = client.get("/api/dashboard/recent-incidents", params={"page": 3, "page_size": 2}, headers=h).json()
    assert [i["incident_ref"] for i in page3["items"]] == ["T-1"]
    assert client.get("/api/dashboard/recent-incidents", params={"page_size": 1000}, headers=h).status_code == 422


def test_reference_lists_come_from_database(client, actors):
    h = actors["headers"]["officer"]
    types = [t["name"] for t in client.get("/api/reference/fraud-types", headers=h).json()]
    assert len(types) == 8 and "Suspicious CHD Reversal" in types
    statuses = [s["name"] for s in client.get("/api/reference/statuses", headers=h).json()]
    assert statuses[0] == "Draft" and "Reopened" in statuses
