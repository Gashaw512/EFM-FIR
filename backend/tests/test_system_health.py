import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select

from app.models import AuditLog, SystemHealthRun
from app.services import system_health
from scripts import efm_fir_diagnostics as linux_diagnostics


def _payload(*, status="passed", logs=None):
    stamp = datetime.now(UTC).isoformat()
    checks = [{
        "name": "Synthetic service check", "component": "Application services", "status": status,
        "actual": "active", "expected": "active", "severity": "info", "timestamp": stamp,
        "duration_ms": 5, "message": "Synthetic diagnostic result", "recommended_action": None,
    }, {
        "name": "Backend database readiness", "component": "Application connectivity", "status": "passed",
        "actual": "HTTP 200", "expected": "HTTP 200", "severity": "info", "timestamp": stamp,
        "duration_ms": 2, "message": "Synthetic database readiness", "recommended_action": None,
    }]
    return {"started_at": stamp, "completed_at": stamp, "duration_ms": 20,
            "checks": checks, "logs": logs or []}


def _mock_runner(monkeypatch, payload):
    calls = []

    class Completed:
        returncode = 0
        stdout = json.dumps(payload)
        stderr = ""

    def run(args, **kwargs):
        calls.append((args, kwargs))
        return Completed()

    monkeypatch.setattr(system_health.subprocess, "run", run)
    monkeypatch.setattr(system_health, "_last_started", 0.0)
    return calls


def test_system_health_check_is_admin_only_audited_and_persisted(client, actors, db, monkeypatch):
    payload = _payload(logs=[{"source": "backend", "timestamp": datetime.now(UTC).isoformat(),
                             "level": "error", "message": "Synthetic service error"}])
    calls = _mock_runner(monkeypatch, payload)
    response = client.post("/api/admin/system-health/run", headers=actors["headers"]["admin"])
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["overall_status"] == "Healthy"
    assert body["passed_count"] == 3  # supplied checks plus actual configured DB transport
    assert body["logs"][0]["message"] == "Synthetic service error"
    assert calls[0][0] == [system_health.RUNNER, "-n", system_health.DIAGNOSTIC_SCRIPT]
    assert calls[0][1]["timeout"] == system_health.RUN_TIMEOUT_SECONDS
    row = db.get(SystemHealthRun, body["id"])
    assert row is not None and row.initiated_by_id == actors["users"]["admin"].id
    audit = db.scalar(select(AuditLog).where(AuditLog.action == "SYSTEM_HEALTH_CHECK_RUN"))
    assert audit is not None and audit.record_ref == body["id"]
    latest = client.get("/api/admin/system-health", headers=actors["headers"]["admin"])
    assert latest.status_code == 200 and latest.json()["id"] == body["id"]
    history = client.get("/api/admin/system-health/history", headers=actors["headers"]["admin"])
    assert history.status_code == 200 and history.json()["total"] == 1


def test_health_logs_are_filtered_bounded_and_audited(client, actors, db, monkeypatch):
    now = datetime.now(UTC)
    logs = [
        {"source": "backend", "timestamp": now.isoformat(), "level": "error", "message": "backend error"},
        {"source": "nginx_error", "timestamp": now.isoformat(), "level": "warning", "message": "proxy warning"},
        {"source": "postgresql", "timestamp": (now - timedelta(days=2)).isoformat(), "level": "info", "message": "db info"},
    ]
    _mock_runner(monkeypatch, _payload(logs=logs))
    run = client.post("/api/admin/system-health/run", headers=actors["headers"]["admin"])
    assert run.status_code == 200
    response = client.get("/api/admin/system-health/logs", params={"source": "backend", "level": "error",
                           "since_minutes": 120, "limit": 5}, headers=actors["headers"]["admin"])
    assert response.status_code == 200
    assert response.json()["total"] == 1 and response.json()["items"][0]["message"] == "backend error"
    assert db.scalar(select(AuditLog).where(AuditLog.action == "SYSTEM_HEALTH_LOGS_VIEWED")) is not None
    assert client.get("/api/admin/system-health/logs", params={"limit": 201},
                      headers=actors["headers"]["admin"]).status_code == 422


def test_health_runner_timeout_returns_unknown_without_traceback(client, actors, monkeypatch):
    def timeout(*_args, **_kwargs):
        raise system_health.subprocess.TimeoutExpired(cmd="fixed-runner", timeout=65)

    monkeypatch.setattr(system_health.subprocess, "run", timeout)
    monkeypatch.setattr(system_health, "_last_started", 0.0)
    response = client.post("/api/admin/system-health/run", headers=actors["headers"]["admin"])
    assert response.status_code == 200
    assert response.json()["overall_status"] == "Unknown"
    assert "traceback" not in response.text.casefold()


def test_health_check_rejects_concurrent_runs(client, actors):
    system_health._run_lock.acquire()
    try:
        response = client.post("/api/admin/system-health/run", headers=actors["headers"]["admin"])
        assert response.status_code == 409
    finally:
        system_health._run_lock.release()


def test_health_check_rate_limited(client, actors, monkeypatch):
    _mock_runner(monkeypatch, _payload())
    first = client.post("/api/admin/system-health/run", headers=actors["headers"]["admin"])
    assert first.status_code == 200
    second = client.post("/api/admin/system-health/run", json={"command": "uname -a"},
                         headers=actors["headers"]["admin"])
    assert second.status_code == 429


def test_diagnostic_script_redacts_sensitive_values():
    output = linux_diagnostics.safe_message(
        "authorization=Bearer-synthetic-secret account=1234567890123456 email=test@example.invalid"
    )
    assert "Bearer-synthetic-secret" not in output
    assert "1234567890123456" not in output
    assert "test@example.invalid" not in output


def test_one_script_check_failure_does_not_stop_later_checks(monkeypatch):
    monkeypatch.setattr(Path, "is_file", lambda _self: True)
    outcomes = iter([(3, "inactive", 2, ""), (0, "active", 1, "")])
    calls = []

    def run(args, **_kwargs):
        calls.append(args)
        return next(outcomes)

    monkeypatch.setattr(linux_diagnostics, "run", run)
    checks = []
    linux_diagnostics.add_command_check(checks, "first", "test", ["/usr/bin/systemctl", "is-active"],
                                        "active", "check service")
    linux_diagnostics.add_command_check(checks, "second", "test", ["/usr/bin/systemctl", "is-active"],
                                        "active", "check service")
    assert [item["status"] for item in checks] == ["failed", "passed"]
    assert len(calls) == 2


def test_diagnostic_runner_handles_missing_permission_and_timeout(monkeypatch):
    def missing(*_args, **_kwargs):
        raise FileNotFoundError()
    monkeypatch.setattr(linux_diagnostics.subprocess, "run", missing)
    assert linux_diagnostics.run(["/fixed/utility"])[3] == "Required utility is not installed"

    def denied(*_args, **_kwargs):
        raise PermissionError()
    monkeypatch.setattr(linux_diagnostics.subprocess, "run", denied)
    assert linux_diagnostics.run(["/fixed/utility"])[3] == "Permission denied"

    def timeout(*_args, **_kwargs):
        raise linux_diagnostics.subprocess.TimeoutExpired(cmd="fixed", timeout=1)
    monkeypatch.setattr(linux_diagnostics.subprocess, "run", timeout)
    assert linux_diagnostics.run(["/fixed/utility"])[3] == "Check exceeded its time limit"


def test_script_reports_missing_utility_without_crashing(monkeypatch):
    monkeypatch.setattr(Path, "is_file", lambda _self: False)
    checks = []
    ok, output = linux_diagnostics.add_command_check(checks, "Missing utility", "test",
        ["/fixed/missing-tool"], "available", "install only through approved host procedures")
    assert not ok and output == ""
    assert checks[0]["status"] == "unknown"
    assert "missing-tool" in checks[0]["message"]


def test_backend_never_returns_runner_stderr_or_invalid_json(monkeypatch):
    class Failed:
        returncode = 1
        stdout = ""
        stderr = "secret diagnostic payload"

    monkeypatch.setattr(system_health.subprocess, "run", lambda *_args, **_kwargs: Failed())
    failed = system_health._run_script()
    assert "secret diagnostic payload" not in json.dumps(failed)

    class Invalid:
        returncode = 0
        stdout = "not-json"
        stderr = ""

    monkeypatch.setattr(system_health.subprocess, "run", lambda *_args, **_kwargs: Invalid())
    invalid = system_health._run_script()
    assert invalid["checks"][0]["status"] == "unknown"
    assert "traceback" not in json.dumps(invalid).casefold()


def test_unix_socket_database_does_not_require_local_tcp_listener(monkeypatch):
    from types import SimpleNamespace

    monkeypatch.setattr(system_health, "get_settings", lambda: SimpleNamespace(
        database_url="postgresql+psycopg://synthetic@/efm_fir_test?host=%2Fvar%2Frun%2Fpostgresql"
    ))
    payload = _payload()
    payload["checks"].append({"name": "Backend database readiness", "component": "Connectivity",
        "status": "passed", "actual": "HTTP 200", "expected": "HTTP 200", "severity": "info",
        "timestamp": datetime.now(UTC).isoformat(), "duration_ms": 1, "message": "connected"})
    payload["checks"].append({"name": "PostgreSQL TCP listener", "component": "Network", "status": "warning",
        "actual": "No TCP listener on 5432", "expected": "TCP or Unix socket", "severity": "warning",
        "timestamp": datetime.now(UTC).isoformat(), "duration_ms": 1, "message": "No local TCP port"})
    system_health._append_db_transport(payload)
    listener = next(item for item in payload["checks"] if item["name"] == "PostgreSQL TCP listener")
    assert listener["status"] == "passed"
    assert listener["actual"] == "Unix socket"
    assert "Unix socket" in listener["message"]


def test_database_advisory_lock_blocks_cross_worker_check(client, actors, db, monkeypatch):
    from sqlalchemy import func, select

    monkeypatch.setattr(system_health, "_last_started", 0.0)
    db.execute(select(func.pg_advisory_xact_lock(system_health.DB_ADVISORY_LOCK_ID)))
    response = client.post("/api/admin/system-health/run", headers=actors["headers"]["admin"])
    assert response.status_code == 409
    db.rollback()
