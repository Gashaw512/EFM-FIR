"""Run the fixed, read-only Linux diagnostic and persist bounded reports."""
from datetime import UTC, datetime, timedelta
import json
import logging
import subprocess
import threading
import time
import uuid
from typing import Any

from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import SystemHealthRun
from app.schemas.system_health import (
    HealthCheckResult, HealthLogEntry, OverallHealthStatus, SystemHealthHistory,
    SystemHealthLogPage, SystemHealthReport, SystemHealthRunResult,
)
from app.services.audit import record_audit

LOGGER = logging.getLogger("efm.diagnostics")
DIAGNOSTIC_SCRIPT = "/usr/local/libexec/efm-fir-diagnostics"
RUNNER = "/usr/bin/sudo"
RUN_TIMEOUT_SECONDS = 120
MINIMUM_RUN_INTERVAL_SECONDS = 60
RETENTION_DAYS = 90
MAX_LOG_LINES = 200
DB_ADVISORY_LOCK_ID = 0x45464D464952
ALLOWED_LOG_SOURCES = {"backend", "nginx_error", "nginx_access", "postgresql"}
ALLOWED_LOG_LEVELS = {"error", "warning", "info"}

_run_lock = threading.Lock()
_last_started = 0.0


def reset_limiter_for_tests() -> None:
    global _last_started
    _last_started = 0.0
    if _run_lock.locked():
        _run_lock.release()


def _unknown_check(message: str, *, actual: str = "not available", duration_ms: int = 0) -> dict[str, Any]:
    stamp = datetime.now(UTC).isoformat()
    return {
        "name": "Linux diagnostic runner", "component": "Application services", "status": "unknown",
        "actual": actual, "expected": "fixed diagnostic script completes", "severity": "warning",
        "timestamp": stamp, "duration_ms": max(0, duration_ms), "message": message,
        "recommended_action": "Ask the Linux administrator to verify the approved diagnostic script and restricted sudo rule.",
    }


def _make_unknown_payload(message: str, *, actual: str = "not available", duration_ms: int = 0,
                          started_at: str | None = None) -> dict[str, Any]:
    stamp = datetime.now(UTC).isoformat()
    check = _unknown_check(message, actual=actual, duration_ms=duration_ms)
    return {"started_at": started_at or stamp, "completed_at": stamp, "duration_ms": max(0, duration_ms), "overall_status": "Unknown",
            "passed_count": 0, "warning_count": 1, "failed_count": 0, "checks": [check], "logs": []}


def _bounded_int(value: Any, default: int, maximum: int) -> int:
    try:
        return max(0, min(int(value), maximum))
    except (TypeError, ValueError, OverflowError):
        return default


def _safe_timestamp(value: Any) -> str:
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=UTC)
            return parsed.astimezone(UTC).isoformat()
        except ValueError:
            pass
    return datetime.now(UTC).isoformat()


def _run_script() -> dict[str, Any]:
    """Invoke one fixed root-owned script with no user-controlled arguments."""
    started_monotonic = time.monotonic()
    started_at = datetime.now(UTC).isoformat()
    try:
        result = subprocess.run([RUNNER, "-n", "--", DIAGNOSTIC_SCRIPT], capture_output=True, text=True,
                                encoding="utf-8", errors="replace",
                                timeout=RUN_TIMEOUT_SECONDS, check=False,
                                env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"})
    except subprocess.TimeoutExpired:
        LOGGER.warning("System diagnostic script timed out")
        duration_ms = int((time.monotonic() - started_monotonic) * 1000)
        return _make_unknown_payload(
            "The fixed diagnostic exceeded its time limit. Check service response times and the approved runner.",
            actual=f"Timed out after {RUN_TIMEOUT_SECONDS} seconds", duration_ms=duration_ms, started_at=started_at,
        )
    except FileNotFoundError:
        LOGGER.warning("System diagnostic runner or fixed script is missing")
        duration_ms = int((time.monotonic() - started_monotonic) * 1000)
        return _make_unknown_payload("The approved diagnostic runner or script is missing.",
                                     actual="runner or script not found", duration_ms=duration_ms, started_at=started_at)
    except PermissionError:
        LOGGER.warning("System diagnostic runner is not permitted")
        duration_ms = int((time.monotonic() - started_monotonic) * 1000)
        return _make_unknown_payload("The application account is not permitted to run the approved diagnostic.",
                                     actual="permission denied", duration_ms=duration_ms, started_at=started_at)
    except OSError:
        LOGGER.warning("System diagnostic runner could not be executed")
        duration_ms = int((time.monotonic() - started_monotonic) * 1000)
        return _make_unknown_payload("The approved diagnostic runner could not be executed.",
                                     actual="operating system could not execute runner", duration_ms=duration_ms,
                                     started_at=started_at)
    duration_ms = int((time.monotonic() - started_monotonic) * 1000)
    if result.returncode != 0:
        # Do not return stderr: sudo/systemd diagnostics can contain host details.
        stderr_present = bool(result.stderr and result.stderr.strip())
        LOGGER.warning("System diagnostic script exited unsuccessfully (code=%s stderr_present=%s)",
                       result.returncode, stderr_present)
        reason = (result.stderr or "").casefold()
        if "no new privileges" in reason or "no_new_privs" in reason:
            message = "systemd NoNewPrivileges blocks the restricted sudo privilege transition. Verify the approved service drop-in."
            actual = "systemd NoNewPrivileges blocked sudo"
        elif "a password is required" in reason or "not allowed to execute" in reason:
            message = "Restricted non-interactive sudo authorization denied the fixed diagnostic command."
            actual = "sudo authorization denied"
        elif "no such file or directory" in reason or "command not found" in reason:
            message = "The fixed diagnostic script or its interpreter is missing."
            actual = "fixed script or interpreter not found"
        elif "permission denied" in reason:
            message = "The fixed diagnostic script is not executable by the approved runner."
            actual = "fixed script permission denied"
        else:
            message = "The fixed diagnostic command returned a non-zero exit code; sensitive command output was withheld."
            actual = f"exit status {result.returncode}"
        return _make_unknown_payload(message, actual=actual, duration_ms=duration_ms, started_at=started_at)
    try:
        payload = json.loads((result.stdout or "").lstrip("\ufeff \t\r\n"))
    except (json.JSONDecodeError, TypeError):
        LOGGER.error("System diagnostic script returned invalid structured output")
        return _make_unknown_payload("The diagnostic command completed but did not return valid JSON.",
                                     actual=f"unreadable JSON output ({len(result.stdout or '')} bytes)",
                                     duration_ms=duration_ms, started_at=started_at)
    if not isinstance(payload, dict) or not isinstance(payload.get("checks"), list) or not isinstance(payload.get("logs"), list):
        LOGGER.error("System diagnostic script returned an invalid report shape")
        return _make_unknown_payload("The diagnostic command returned JSON with an invalid report structure.",
                                     actual="invalid JSON report structure", duration_ms=duration_ms,
                                     started_at=started_at)
    return payload


def _safe_payload(payload: dict[str, Any]) -> dict[str, Any]:
    checks = []
    for item in payload["checks"]:
        if not isinstance(item, dict):
            continue
        raw_status = item.get("status")
        state = raw_status if isinstance(raw_status, str) and raw_status in {"passed", "warning", "failed", "unknown"} else "unknown"
        checks.append({
            "name": str(item.get("name", "Unspecified check"))[:100],
            "component": str(item.get("component", "Other"))[:80],
            "status": state,
            "actual": item.get("actual"),
            "expected": str(item.get("expected", "Not specified"))[:200],
            "severity": str(item.get("severity", "warning"))[:16],
            "timestamp": _safe_timestamp(item.get("timestamp")),
            "duration_ms": _bounded_int(item.get("duration_ms", 0), 0, 120_000),
            "message": str(item.get("message", ""))[:500],
            "recommended_action": str(item["recommended_action"])[:300] if item.get("recommended_action") else None,
        })
    logs = []
    for item in payload["logs"]:
        if (not isinstance(item, dict) or not isinstance(item.get("source"), str)
                or not isinstance(item.get("level"), str)
                or item.get("source") not in ALLOWED_LOG_SOURCES or item.get("level") not in ALLOWED_LOG_LEVELS):
            continue
        logs.append({"source": item["source"], "timestamp": _safe_timestamp(item.get("timestamp")),
                     "level": item["level"], "message": str(item.get("message", ""))[:500]})
    passed = sum(c["status"] == "passed" for c in checks)
    warnings = sum(c["status"] in {"warning", "unknown"} for c in checks)
    failed = sum(c["status"] == "failed" for c in checks)
    overall: OverallHealthStatus = "Critical" if failed else "Warning" if warnings else "Healthy"
    if not checks or (not passed and not failed):
        overall = "Unknown"
    return {
        "started_at": _safe_timestamp(payload.get("started_at")),
        "completed_at": _safe_timestamp(payload.get("completed_at")),
        "duration_ms": _bounded_int(payload.get("duration_ms", 0), 0, RUN_TIMEOUT_SECONDS * 1000),
        "overall_status": overall, "passed_count": passed, "warning_count": warnings,
        "failed_count": failed, "checks": checks, "logs": logs,
    }


def _safe_db_transport() -> tuple[str, str]:
    """Return database transport information without exposing credentials."""
    try:
        url = make_url(get_settings().database_url)
        socket_host = url.query.get("host")
        if (socket_host and str(socket_host).startswith("/")) or (url.host is None and not socket_host):
            return "Unix socket", "Configured PostgreSQL connection uses a Unix socket."
        host = url.host or "unknown host"
        port = url.port or 5432
        if host.casefold().rstrip(".") in {"localhost", "127.0.0.1", "::1"}:
            return "Local TCP", f"Configured PostgreSQL TCP endpoint: {host}:{port}."
        return "Remote TCP", f"Configured PostgreSQL host: {host}:{port}; listener is outside this server."
    except Exception:
        return "Unknown", "Configured PostgreSQL connection method could not be determined safely."


def _append_db_transport(payload: dict[str, Any]) -> None:
    transport, message = _safe_db_transport()
    stamp = datetime.now(UTC).isoformat()
    checks = payload["checks"]
    ready = next((c for c in checks if c.get("name") == "Backend database readiness"), None)
    is_ready = bool(ready and ready.get("status") == "passed")
    readiness_failed = bool(ready and ready.get("status") == "failed")
    state = "passed" if is_ready else "failed" if readiness_failed else "unknown"
    checks.append({"name": "PostgreSQL connection method", "component": "Network and database",
        "status": state, "actual": transport, "expected": "uses the configured PostgreSQL transport",
        "severity": "info" if is_ready else "critical" if readiness_failed else "warning",
        "timestamp": stamp, "duration_ms": 0,
        "message": message if is_ready else "The backend database readiness check failed."
                   if readiness_failed else "No database readiness result was returned by the diagnostic runner.",
        "recommended_action": None if is_ready else "Review the PostgreSQL service and runtime connection configuration."
        if readiness_failed else "Rerun diagnostics after the fixed runner completes."})
    listener = next((item for item in checks if item.get("name") == "PostgreSQL TCP listener"), None)
    if listener and transport != "Unknown":
        listener.update(status="passed" if is_ready else state, actual=transport,
                        expected="uses the configured PostgreSQL transport",
                        severity="info" if is_ready else "critical" if readiness_failed else "warning",
                        message=(f"Database readiness confirms the configured {transport} connection."
                                 if is_ready else "PostgreSQL readiness failed."
                                 if readiness_failed else "No database readiness result was returned by the diagnostic runner."),
                        recommended_action=None if is_ready else "Review PostgreSQL service and connection configuration."
                        if readiness_failed else "Rerun diagnostics after the fixed runner completes.")
    passed = sum(c.get("status") == "passed" for c in checks)
    warnings = sum(c.get("status") in {"warning", "unknown"} for c in checks)
    failed = sum(c.get("status") == "failed" for c in checks)
    overall = "Critical" if failed else "Warning" if warnings else "Healthy"
    if not passed and not failed and checks:
        overall = "Unknown"
    payload.update(passed_count=passed, warning_count=warnings, failed_count=failed, overall_status=overall)


def _report(row: SystemHealthRun, actor: str, *, include_logs: bool = False):
    data = dict(id=row.id, initiated_by=actor, started_at=row.started_at, completed_at=row.completed_at,
                duration_ms=row.duration_ms, overall_status=row.overall_status, passed_count=row.passed_count,
                warning_count=row.warning_count, failed_count=row.failed_count,
                checks=[HealthCheckResult.model_validate(x) for x in row.checks])
    if include_logs:
        return SystemHealthRunResult(**data, logs=[HealthLogEntry.model_validate(x) for x in row.logs])
    return SystemHealthReport(**data)


def latest(db: Session):
    row = db.scalar(select(SystemHealthRun).order_by(SystemHealthRun.completed_at.desc()).limit(1))
    if row is None:
        return None
    from app.models import AppUser
    return _report(row, db.scalar(select(AppUser.full_name).where(AppUser.id == row.initiated_by_id)) or "Unavailable", include_logs=True)


def run_health_check(db: Session, actor_id: uuid.UUID, actor_name: str) -> SystemHealthRunResult:
    global _last_started
    if not _run_lock.acquire(blocking=False):
        raise HTTPException(409, "A system health check is already running")
    try:
        db_lock = db.scalar(select(func.pg_try_advisory_xact_lock(DB_ADVISORY_LOCK_ID)))
        if not db_lock:
            db.rollback()
            raise HTTPException(409, "A system health check is already running")
        now_mono = time.monotonic()
        latest_completed = db.scalar(select(func.max(SystemHealthRun.completed_at)))
        if latest_completed and datetime.now(UTC) - latest_completed < timedelta(seconds=MINIMUM_RUN_INTERVAL_SECONDS):
            retry_after = max(1, int(MINIMUM_RUN_INTERVAL_SECONDS - (datetime.now(UTC) - latest_completed).total_seconds()))
            db.rollback()
            raise HTTPException(429, f"A system check completed recently. Try again in {retry_after} seconds.",
                                headers={"Retry-After": str(retry_after)})
        if now_mono - _last_started < MINIMUM_RUN_INTERVAL_SECONDS:
            retry_after = max(1, int(MINIMUM_RUN_INTERVAL_SECONDS - (now_mono - _last_started)))
            db.rollback()
            raise HTTPException(429, f"A system check was started recently. Try again in {retry_after} seconds.",
                                headers={"Retry-After": str(retry_after)})
        _last_started = now_mono
        payload = _safe_payload(_run_script())
        _append_db_transport(payload)
        row = SystemHealthRun(
            id=uuid.uuid4(), initiated_by_id=actor_id,
            started_at=datetime.fromisoformat(payload["started_at"]),
            completed_at=datetime.fromisoformat(payload["completed_at"]),
            duration_ms=payload["duration_ms"], overall_status=payload["overall_status"],
            passed_count=payload["passed_count"], warning_count=payload["warning_count"],
            failed_count=payload["failed_count"], checks=payload["checks"], logs=payload["logs"],
        )
        db.add(row)
        record_audit(db, user_id=actor_id, action="SYSTEM_HEALTH_CHECK_RUN", record_type="system_health_run",
                     record_ref=str(row.id), new_value={"overall_status": row.overall_status,
                     "passed_count": row.passed_count, "warning_count": row.warning_count,
                     "failed_count": row.failed_count}, details="Administrator initiated a read-only system diagnostic.")
        cutoff = datetime.now(UTC) - timedelta(days=RETENTION_DAYS)
        expired_count = db.scalar(select(func.count(SystemHealthRun.id)).where(SystemHealthRun.completed_at < cutoff)) or 0
        if expired_count:
            record_audit(db, user_id=actor_id, action="SYSTEM_HEALTH_HISTORY_RETAINED",
                         record_type="system_health_run", details=f"Removed {expired_count} diagnostics older than {RETENTION_DAYS} days.")
            db.execute(delete(SystemHealthRun).where(SystemHealthRun.completed_at < cutoff))
        db.commit()
        db.refresh(row)
        LOGGER.info("System health check completed status=%s check_count=%d", row.overall_status, len(row.checks))
        return _report(row, actor_name, include_logs=True)
    except HTTPException:
        if db.in_transaction():
            db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        LOGGER.error("System health report could not be stored (failure_type=%s)", type(exc).__name__)
        raise HTTPException(503, "System health report could not be saved") from None
    finally:
        _run_lock.release()


def history(db: Session, page: int, page_size: int) -> SystemHealthHistory:
    from app.models import AppUser
    total = db.scalar(select(func.count(SystemHealthRun.id))) or 0
    rows = db.execute(select(SystemHealthRun, AppUser.full_name).join(AppUser, AppUser.id == SystemHealthRun.initiated_by_id)
                      .order_by(SystemHealthRun.completed_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return SystemHealthHistory(items=[_report(row, actor) for row, actor in rows], total=total, page=page, page_size=page_size)


def logs(db: Session, *, source: str | None, level: str | None, since_minutes: int | None, limit: int,
         actor_id: uuid.UUID) -> SystemHealthLogPage:
    row = db.scalar(select(SystemHealthRun).order_by(SystemHealthRun.completed_at.desc()).limit(1))
    if row is None:
        return SystemHealthLogPage(run_id=None, generated_at=None, items=[], total=0, limit=limit)
    entries = [HealthLogEntry.model_validate(item) for item in row.logs]
    if source:
        entries = [entry for entry in entries if entry.source == source]
    if level:
        entries = [entry for entry in entries if entry.level == level]
    if since_minutes is not None:
        threshold = datetime.now(UTC) - timedelta(minutes=since_minutes)
        entries = [entry for entry in entries if entry.timestamp >= threshold]
    entries.sort(key=lambda item: item.timestamp, reverse=True)
    total = len(entries)
    selected = entries[:limit]
    record_audit(db, user_id=actor_id, action="SYSTEM_HEALTH_LOGS_VIEWED", record_type="system_health_run",
                 record_ref=str(row.id), details=f"source={source or 'all'}; level={level or 'all'}; returned={len(selected)}")
    db.commit()
    return SystemHealthLogPage(run_id=row.id, generated_at=row.completed_at, items=selected, total=total, limit=limit)
