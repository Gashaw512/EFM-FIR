from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.db.session import get_db
from app.main import app


def test_liveness(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_db_health_connected_to_real_postgres(client):
    res = client.get("/api/health/db")
    assert res.status_code == 200
    assert res.json()["database"] == "connected"


def test_db_health_returns_503_when_database_fails():
    class Broken:
        def execute(self, *a, **k):
            raise OperationalError("SELECT 1", {}, Exception("down"))

    app.dependency_overrides[get_db] = lambda: Broken()
    try:
        assert TestClient(app).get("/api/health/db").status_code == 503
    finally:
        app.dependency_overrides.clear()
