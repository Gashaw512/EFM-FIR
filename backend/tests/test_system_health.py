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
    assert calls[0][0] == [system_health.RUNNER, "-n", "--", system_health.DIAGNOSTIC_SCRIPT]
    assert calls[0][1]["timeout"] == system_health.RUN_TIMEOUT_SECONDS
    assert calls[0][1]["capture_output"] is True and calls[0][1]["text"] is True
    assert calls[0][1].get("shell", False) is False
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
        raise system_health.subprocess.TimeoutExpired(cmd="fixed-runner", timeout=system_health.RUN_TIMEOUT_SECONDS)

    monkeypatch.setattr(system_health.subprocess, "run", timeout)
    monkeypatch.setattr(system_health, "_last_started", 0.0)
    response = client.post("/api/admin/system-health/run", headers=actors["headers"]["admin"])
    assert response.status_code == 200
    assert response.json()["overall_status"] == "Unknown"
    assert "Timed out" in response.json()["checks"][0]["actual"]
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
    assert int(second.headers["retry-after"]) > 0


def test_diagnostic_script_redacts_sensitive_values():
    output = linux_diagnostics.safe_message(
        "authorization=Bearer-synthetic-secret account=1234567890123456 email=test@example.invalid"
    )
    assert "Bearer-synthetic-secret" not in output
    assert "1234567890123456" not in output
    assert "test@example.invalid" not in output
    error_line = '2026/11/26 10:20:00 [error] request: "GET /victim/PII?account=123456789"'
    assert "/victim/PII" not in linux_diagnostics.safe_message(error_line)


def test_nginx_logs_withhold_access_request_data_and_keep_error_severity(monkeypatch):
    access_line = '192.0.2.10 - - [26/Nov/2026:10:20:00 +0000] "GET /victims/name?account=123456789 HTTP/1.1" 500 12 "-" "synthetic"'
    error_line = '2026/11/26 10:20:01 [error] request: "GET /victims/name?account=123456789 HTTP/1.1"'
    monkeypatch.setattr(Path, "is_file", lambda _self: True)

    def fake_run(args, **_kwargs):
        if args[0] == "/usr/bin/tail":
            return (0, access_line if "access" in args[-1] else error_line, 1, "")
        return (0, "", 1, "")

    monkeypatch.setattr(linux_diagnostics, "run", fake_run)
    logs, checks = linux_diagnostics.collect_logs("efm-fir.service")
    access = next(item for item in logs if item["source"] == "nginx_access")
    error = next(item for item in logs if item["source"] == "nginx_error")
    assert access["level"] == "error"
    assert "HTTP 500" in access["message"]
    assert "/victims/name" not in access["message"] and "123456789" not in access["message"]
    assert "/victims/name" not in error["message"] and "123456789" not in error["message"]
    assert all(item["status"] == "passed" for item in checks)


def test_missing_and_empty_nginx_logs_are_reported_without_shared_log_fallback(monkeypatch):
    monkeypatch.setattr(Path, "is_file", lambda _self: False)
    monkeypatch.setattr(linux_diagnostics, "run", lambda *_args, **_kwargs: (0, "", 1, ""))
    _, missing_checks = linux_diagnostics.collect_logs("efm-fir.service")
    assert any(item["name"] == "nginx_access logs" and item["status"] == "warning"
               and "not configured" in item["actual"] for item in missing_checks)

    monkeypatch.setattr(Path, "is_file", lambda _self: True)
    _, empty_checks = linux_diagnostics.collect_logs("efm-fir.service")
    assert any(item["name"] == "nginx_access logs" and item["status"] == "passed"
               and item["actual"] == 0 for item in empty_checks)


def test_nginx_log_permission_failure_is_distinct_from_empty_file(monkeypatch):
    monkeypatch.setattr(Path, "is_file", lambda _self: True)

    def permission_denied(args, **_kwargs):
        if args[0] == "/usr/bin/tail":
            return (None, "", 1, "Permission denied")
        return (0, "", 1, "")

    monkeypatch.setattr(linux_diagnostics, "run", permission_denied)
    logs, checks = linux_diagnostics.collect_logs("efm-fir.service")
    assert logs == []
    assert any(item["name"] == "nginx_error logs" and item["status"] == "warning"
               and "cannot read" in item["message"] for item in checks)


def test_deployment_revision_metadata_is_validated_and_optional():
    class RevisionFile:
        value = ""

        def read_text(self, encoding):
            if self.value == "<missing>":
                raise FileNotFoundError()
            return self.value

    revision_file = RevisionFile()
    checks = []
    revision = "A" * 40
    revision_file.value = revision
    assert linux_diagnostics.add_revision_check(checks, revision_file) == revision.lower()
    assert checks[-1]["status"] == "passed"

    missing_checks = []
    revision_file.value = "<missing>"
    assert linux_diagnostics.add_revision_check(missing_checks, revision_file) == "not available"
    assert missing_checks[-1]["status"] == "unknown"
    assert missing_checks[-1]["severity"] == "warning"
    assert "application health is evaluated separately" in missing_checks[-1]["message"]

    revision_file.value = "not-a-commit"
    invalid_checks = []
    assert linux_diagnostics.add_revision_check(invalid_checks, revision_file) == "not available"
    assert invalid_checks[-1]["status"] == "unknown"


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


def test_systemd_no_new_privileges_is_explained_for_fixed_sudo_runner(monkeypatch):
    monkeypatch.setattr(linux_diagnostics, "run", lambda *_args, **_kwargs: (0, "yes", 1, ""))
    checks = []
    linux_diagnostics.add_sudo_compatibility_check(checks, "efm-fir.service")
    assert checks[0]["status"] == "warning"
    assert checks[0]["actual"] == "yes"
    assert "prevents this service" in checks[0]["message"]
    assert "do not broaden sudoers" in checks[0]["recommended_action"]

    monkeypatch.setattr(linux_diagnostics, "run", lambda *_args, **_kwargs: (0, "no", 1, ""))
    checks = []
    linux_diagnostics.add_sudo_compatibility_check(checks, "efm-fir.service")
    assert checks[0]["status"] == "passed"


def test_service_account_check_matches_restricted_sudo_identity(monkeypatch):
    monkeypatch.setattr(linux_diagnostics, "run", lambda *_args, **_kwargs: (0, "efmfir", 1, ""))
    checks = []
    linux_diagnostics.add_service_user_check(checks, "efm-fir.service")
    assert checks[0]["status"] == "passed"
    assert checks[0]["actual"] == "efmfir"

    monkeypatch.setattr(linux_diagnostics, "run", lambda *_args, **_kwargs: (0, "root", 1, ""))
    checks = []
    linux_diagnostics.add_service_user_check(checks, "efm-fir.service")
    assert checks[0]["status"] == "warning"
    assert "differs" in checks[0]["message"]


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
    assert failed["checks"][0]["actual"] == "exit status 1"
    assert failed["duration_ms"] >= 0

    class Invalid:
        returncode = 0
        stdout = "not-json"
        stderr = ""

    monkeypatch.setattr(system_health.subprocess, "run", lambda *_args, **_kwargs: Invalid())
    invalid = system_health._run_script()
    assert invalid["checks"][0]["status"] == "unknown"
    assert "unreadable JSON" in invalid["checks"][0]["actual"]
    assert "traceback" not in json.dumps(invalid).casefold()


def test_backend_sanitizes_valid_json_with_malformed_optional_fields():
    payload = system_health._safe_payload({
        "started_at": "bad timestamp", "completed_at": "also bad", "duration_ms": "not-a-number",
        "checks": [{"name": "test", "component": "test", "status": [], "actual": None,
                    "expected": "ok", "severity": "info", "timestamp": "bad timestamp",
                    "duration_ms": "NaN", "message": "safe"},
                   {"name": "bad row"}],
        "logs": [{"source": [], "level": "error", "message": "bad"}],
    })
    assert payload["overall_status"] == "Unknown"
    assert payload["duration_ms"] == 0
    assert payload["started_at"] != "bad timestamp" and payload["completed_at"] != "also bad"
    assert payload["checks"][0]["status"] == "unknown"
    assert payload["checks"][0]["timestamp"] != "bad timestamp"
    assert payload["checks"][0]["duration_ms"] == 0
    assert payload["logs"] == []


def test_backend_recognizes_authorized_sudo_failure_without_returning_stderr(monkeypatch):
    class Denied:
        returncode = 1
        stdout = ""
        stderr = "sudo: efmfir is not allowed to execute this command; secret=do-not-return"

    monkeypatch.setattr(system_health.subprocess, "run", lambda *_args, **_kwargs: Denied())
    report = system_health._run_script()
    check = report["checks"][0]
    assert check["actual"] == "sudo authorization denied"
    assert "restricted non-interactive sudo authorization" in check["message"].casefold()
    assert "do-not-return" not in json.dumps(report)

    Denied.stderr = "sudo: /usr/local/libexec/efm-fir-diagnostics: No such file or directory"
    missing_script = system_health._run_script()
    assert missing_script["checks"][0]["actual"] == "fixed script or interpreter not found"

    Denied.stderr = "sudo: The no new privileges flag is set, which prevents sudo from running as root"
    sandboxed = system_health._run_script()
    assert sandboxed["checks"][0]["actual"] == "systemd NoNewPrivileges blocked sudo"


def test_local_tcp_transport_is_healthy_when_database_readiness_succeeds(monkeypatch):
    from types import SimpleNamespace

    monkeypatch.setattr(system_health, "get_settings", lambda: SimpleNamespace(
        database_url="postgresql+psycopg://synthetic@127.0.0.1:5432/efm_fir_test"
    ))
    payload = _payload()
    payload["checks"].append({"name": "PostgreSQL TCP listener", "component": "Network", "status": "warning",
        "actual": "No TCP listener on 5432", "expected": "TCP listener", "severity": "warning",
        "timestamp": datetime.now(UTC).isoformat(), "duration_ms": 1, "message": "No listener"})
    system_health._append_db_transport(payload)
    listener = next(item for item in payload["checks"] if item["name"] == "PostgreSQL TCP listener")
    assert listener["status"] == "passed"
    assert listener["actual"] == "Local TCP"
    assert "readiness confirms" in listener["message"].casefold()


def test_local_tcp_transport_reports_database_readiness_failure(monkeypatch):
    from types import SimpleNamespace

    monkeypatch.setattr(system_health, "get_settings", lambda: SimpleNamespace(
        database_url="postgresql+psycopg://synthetic@localhost:5432/efm_fir_test"
    ))
    payload = _payload()
    readiness = next(item for item in payload["checks"] if item["name"] == "Backend database readiness")
    readiness.update(status="failed", actual="HTTP 503", message="not ready")
    payload["checks"].append({"name": "PostgreSQL TCP listener", "component": "Network", "status": "passed",
        "actual": "127.0.0.1:5432", "expected": "TCP listener", "severity": "info",
        "timestamp": datetime.now(UTC).isoformat(), "duration_ms": 1, "message": "listener found"})
    system_health._append_db_transport(payload)
    transport = next(item for item in payload["checks"] if item["name"] == "PostgreSQL connection method")
    assert transport["actual"] == "Local TCP"
    assert transport["status"] == "failed"
    assert "readiness check failed" in transport["message"].casefold()


def test_missing_runner_database_check_is_unknown_not_false_failure(monkeypatch):
    from types import SimpleNamespace

    monkeypatch.setattr(system_health, "get_settings", lambda: SimpleNamespace(
        database_url="postgresql+psycopg://synthetic@127.0.0.1:5432/efm_fir_test"
    ))
    payload = {"checks": [], "logs": []}
    system_health._append_db_transport(payload)
    transport = next(item for item in payload["checks"] if item["name"] == "PostgreSQL connection method")
    assert transport["status"] == "unknown"
    assert transport["actual"] == "Local TCP"
    assert "no database readiness result" in transport["message"].casefold()
    assert transport["severity"] == "warning"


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
