#!/usr/bin/python3
"""Read-only, fixed-scope Ubuntu diagnostics for the EFM-FIR service.

This script accepts no arguments and never reads environment files. Install it
root-owned and invoke it only through the exact sudoers command documented in
SYSTEM_HEALTH_DIAGNOSTICS.md.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request

TIMEOUT_SECONDS = 5
MAX_LOG_LINES = 200
APP_SERVICE_CANDIDATES = ("efm-fir.service", "efm-fir-api.service")
EXPECTED_APP_USER = "efmfir"
COMMANDS = {
    "systemctl": "/usr/bin/systemctl",
    "curl": "/usr/bin/curl",
    "ss": "/usr/bin/ss",
    "journalctl": "/usr/bin/journalctl",
    "logger": "/usr/bin/logger",
    "runuser": "/usr/sbin/runuser",
}
REVISION_FILE = Path("/opt/efm-fir/current/.efm-fir-revision")
SENSITIVE_PATTERNS = (
    (re.compile(r'(?i)(request:\s*)"[^"]*"'), r'\1"[REDACTED_REQUEST]"'),
    (re.compile(r"(?i)https?://[^\s\"']+"), "[REDACTED_URL]"),
    (re.compile(r"(?i)(password|passwd|secret|token|authorization|api[_-]?key)(\s*[:=]\s*)([^\s,;]+)"), r"\1\2[REDACTED]"),
    (re.compile(r"(?i)(postgres(?:ql)?(?:\+\w+)?://)[^\s/@:]+(?::[^\s/@]*)?@"), r"\1[REDACTED]@"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"), "[REDACTED_TOKEN]"),
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[REDACTED_EMAIL]"),
    (re.compile(r"(?<!\d)(?:\+?\d[\d ()-]{7,}\d)(?!\d)"), "[REDACTED_NUMBER]"),
)


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def safe_message(value: str, limit: int = 500) -> str:
    result = value.replace("\x00", " ").strip()
    for pattern, replacement in SENSITIVE_PATTERNS:
        result = pattern.sub(replacement, result)
    return result[:limit]


def check(name: str, component: str, status: str, actual, expected: str, severity: str,
          message: str, action: str | None = None, duration_ms: int = 0) -> dict:
    return {
        "name": name, "component": component, "status": status, "actual": actual,
        "expected": expected, "severity": severity, "timestamp": now(),
        "duration_ms": duration_ms, "message": safe_message(message),
        "recommended_action": action,
    }


def run(args: list[str], timeout: int = TIMEOUT_SECONDS) -> tuple[int | None, str, int, str | None]:
    started = time.monotonic()
    try:
        result = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                timeout=timeout, check=False,
                                env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"})
        return result.returncode, result.stdout.strip(), int((time.monotonic() - started) * 1000), result.stderr.strip()
    except FileNotFoundError:
        return None, "", int((time.monotonic() - started) * 1000), "Required utility is not installed"
    except PermissionError:
        return None, "", int((time.monotonic() - started) * 1000), "Permission denied"
    except subprocess.TimeoutExpired:
        return None, "", int((time.monotonic() - started) * 1000), "Check exceeded its time limit"
    except OSError:
        return None, "", int((time.monotonic() - started) * 1000), "Operating system could not execute the check"


def add_command_check(checks: list[dict], name: str, component: str, args: list[str], expected: str,
                      action: str, *, success_text: str | None = None) -> tuple[bool, str]:
    started = time.monotonic()
    utility = args[0]
    if not Path(utility).is_file():
        checks.append(check(name, component, "unknown", "utility unavailable", expected, "warning",
                            f"Required utility is unavailable: {Path(utility).name}",
                            f"Ask the Linux administrator to verify {Path(utility).name} is installed."))
        return False, ""
    code, output, duration, error = run(args)
    if error:
        state = "unknown" if "not installed" in error else "warning"
        checks.append(check(name, component, state, error, expected, "warning", error, action, duration))
        return False, ""
    ok = code == 0
    checks.append(check(name, component, "passed" if ok else "failed", success_text or (output or f"exit code {code}"),
                        expected, "info" if ok else "critical",
                        "Check completed." if ok else safe_message(output or f"Command exited with code {code}"),
                        None if ok else action, duration))
    return ok, output


def app_service() -> tuple[str | None, list[dict]]:
    utility = COMMANDS["systemctl"]
    for unit in APP_SERVICE_CANDIDATES:
        code, output, _, _ = run([utility, "show", "--property=LoadState", "--value", unit])
        if code == 0 and output == "loaded":
            return unit, []
    return None, []


def add_sudo_compatibility_check(checks: list[dict], service: str | None) -> None:
    """Detect the systemd hardening option that blocks sudo's privilege transition."""
    if not service:
        checks.append(check("Restricted diagnostic execution", "Application services", "unknown",
            "service unit unavailable", "systemd allows the fixed sudo command to run", "warning",
            "Cannot inspect the EFM-FIR service privilege-transition setting.",
            "Confirm the installed EFM-FIR systemd unit."))
        return
    code, output, duration, error = run([
        COMMANDS["systemctl"], "show", "--property=NoNewPrivileges", "--value", service,
    ])
    value = output.casefold() if code == 0 and not error else "unknown"
    if value == "no":
        checks.append(check("Restricted diagnostic execution", "Application services", "passed", value,
            "NoNewPrivileges=no for the narrowly sudo-enabled EFM-FIR service", "info",
            "The service can invoke its exact sudoers-approved diagnostic command.", duration_ms=duration))
    elif value == "yes":
        checks.append(check("Restricted diagnostic execution", "Application services", "warning", value,
            "NoNewPrivileges=no for the narrowly sudo-enabled EFM-FIR service", "warning",
            "systemd prevents this service from gaining the privilege required by its restricted sudo rule.",
            "After security approval, use a service drop-in to permit the exact sudoers rule; do not broaden sudoers.",
            duration_ms=duration))
    else:
        checks.append(check("Restricted diagnostic execution", "Application services", "unknown", value,
            "systemd privilege-transition setting is readable", "warning",
            error or "Could not determine the systemd privilege-transition setting.",
            "Review the EFM-FIR systemd unit and fixed sudoers command.", duration_ms=duration))


def add_service_user_check(checks: list[dict], service: str | None) -> None:
    if not service:
        checks.append(check("EFM-FIR service account", "Application services", "unknown", "service unit unavailable",
            f"runs as {EXPECTED_APP_USER}", "warning", "Cannot inspect the EFM-FIR systemd service account.",
            "Confirm the installed EFM-FIR service unit."))
        return
    code, output, duration, error = run([
        COMMANDS["systemctl"], "show", "--property=User", "--value", service,
    ])
    actual = output or "root (systemd default)" if code == 0 and not error else "not available"
    ok = code == 0 and not error and output == EXPECTED_APP_USER
    checks.append(check("EFM-FIR service account", "Application services", "passed" if ok else "warning",
        actual, f"runs as {EXPECTED_APP_USER}", "info" if ok else "warning",
        "The API service runs under the expected restricted operating-system account." if ok
        else "The API service account differs from the account granted the restricted diagnostics command.",
        None if ok else "Verify User=efmfir and grant only the fixed diagnostic command in sudoers.", duration_ms=duration))


def http_check(checks: list[dict], name: str, component: str, url: str, expected_status: int,
               action: str) -> None:
    started = time.monotonic()
    request = urllib.request.Request(url, method="GET" if url.endswith("/api/health") or url.endswith("/api/health/db") else "HEAD")
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            code = response.status
            actual = f"HTTP {code}"
    except urllib.error.HTTPError as exc:
        code, actual = exc.code, f"HTTP {exc.code}"
    except (urllib.error.URLError, TimeoutError, OSError):
        code, actual = None, "No response"
    duration = int((time.monotonic() - started) * 1000)
    ok = code == expected_status
    checks.append(check(name, component, "passed" if ok else "failed", actual,
                        f"HTTP {expected_status}", "info" if ok else "critical",
                        "Endpoint responded as expected." if ok else "Endpoint did not respond as expected.",
                        None if ok else action, duration))


def read_proc_cpu() -> float | None:
    try:
        fields = [int(value) for value in Path("/proc/stat").read_text().splitlines()[0].split()[1:]]
        idle1 = fields[3] + (fields[4] if len(fields) > 4 else 0)
        total1 = sum(fields)
        time.sleep(0.15)
        fields = [int(value) for value in Path("/proc/stat").read_text().splitlines()[0].split()[1:]]
        idle2 = fields[3] + (fields[4] if len(fields) > 4 else 0)
        total2 = sum(fields)
        delta = total2 - total1
        return round(100 * (1 - (idle2 - idle1) / delta), 1) if delta > 0 else None
    except (OSError, IndexError, ValueError):
        return None


def add_resource_checks(checks: list[dict]) -> None:
    cpu = read_proc_cpu()
    checks.append(check("CPU usage", "Linux resources", "unknown" if cpu is None else "warning" if cpu >= 90 else "passed",
                        f"{cpu:.1f}%" if cpu is not None else None, "below 90% for a short sample",
                        "warning" if cpu is None or cpu >= 90 else "info",
                        "CPU usage sampled over 150 ms." if cpu is not None else "CPU usage could not be read.",
                        "Review EFM-FIR and host workload if usage remains high." if cpu is None or cpu >= 90 else None))
    try:
        load = os.getloadavg()
        checks.append(check("System load average", "Linux resources", "passed", [round(v, 2) for v in load],
                            "reported for 1, 5, and 15 minutes", "info", "Load average read from the Linux kernel."))
    except (AttributeError, OSError):
        checks.append(check("System load average", "Linux resources", "unknown", None,
                            "reported for 1, 5, and 15 minutes", "warning", "Load average is unavailable."))
    try:
        mem = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            key, value = line.split(":", 1)
            mem[key] = int(value.strip().split()[0]) * 1024
        total, available = mem["MemTotal"], mem.get("MemAvailable")
        pct = round(100 * available / total, 1) if available is not None and total else None
        state = "unknown" if pct is None else "warning" if pct < 10 else "passed"
        checks.append(check("Memory", "Linux resources", state,
            {"total_bytes": total, "available_bytes": available, "available_percent": pct},
            "available memory at least 10%", "warning" if state != "passed" else "info",
            "Memory values read from /proc/meminfo.", "Review host memory pressure." if state != "passed" else None))
    except (OSError, KeyError, ValueError):
        checks.append(check("Memory", "Linux resources", "unknown", None, "memory data readable", "warning",
                            "Memory information could not be read."))
    usage = shutil.disk_usage("/")
    pct = round(100 * usage.used / usage.total, 1) if usage.total else None
    state = "unknown" if pct is None else "warning" if pct >= 90 else "passed"
    checks.append(check("Root filesystem", "Linux resources", state,
        {"total_bytes": usage.total, "available_bytes": usage.free, "used_percent": pct},
        "root filesystem usage below 90%", "warning" if state != "passed" else "info",
        "Root filesystem capacity read-only check.", "Free approved disk space if usage remains high." if state != "passed" else None))
    code, output, duration, error = run(["/usr/bin/df", "-Pi", "/"])
    if error:
        checks.append(check("Root filesystem inodes", "Linux resources", "unknown", error,
                            "inode usage below 90%", "warning", error))
    else:
        line = output.splitlines()[-1].split() if len(output.splitlines()) > 1 else []
        inode_pct = int(line[4].rstrip("%")) if len(line) > 4 and line[4].endswith("%") else None
        state = "unknown" if inode_pct is None else "warning" if inode_pct >= 90 else "passed"
        checks.append(check("Root filesystem inodes", "Linux resources", state, f"{inode_pct}%" if inode_pct is not None else output,
                            "inode usage below 90%", "warning" if state != "passed" else "info",
                            "Root filesystem inode usage checked.", "Review inode-consuming files if usage is high.", duration))
    try:
        seconds = float(Path("/proc/uptime").read_text().split()[0])
        checks.append(check("Server uptime", "Linux resources", "passed", int(seconds), "available", "info",
                            "Uptime in seconds."))
    except (OSError, ValueError, IndexError):
        checks.append(check("Server uptime", "Linux resources", "unknown", None, "available", "warning",
                            "Server uptime could not be read."))


def add_listener_checks(checks: list[dict]) -> list[dict]:
    code, output, duration, error = run([COMMANDS["ss"], "-ltnp"])
    if error:
        for name, port in (("Backend listener", "8000"), ("Nginx listener", "8081")):
            checks.append(check(name, "Network", "unknown", error, f"listening on port {port}", "warning", error))
        return []
    lines = output.splitlines()[1:]
    listeners = []
    for line in lines:
        parts = line.split()
        if len(parts) < 4:
            continue
        local = parts[3]
        if local.endswith(":8000") or local.endswith(":8081") or local.endswith(":5432"):
            proc = re.search(r'users:\(\("([^" ]+)",pid=(\d+)', line)
            listeners.append({"address": local, "process": proc.group(1) if proc else "unknown",
                              "pid": int(proc.group(2)) if proc else None})
    for name, port, bind in (("Backend listener", "8000", "127.0.0.1:8000"),
                             ("Nginx listener", "8081", "172.16.23.22:8081")):
        matches = [item for item in listeners if item["address"].endswith(f":{port}")]
        allowed = any(item["address"] == bind or item["address"].startswith("0.0.0.0:") or item["address"].startswith("*:") for item in matches)
        checks.append(check(name, "Network", "passed" if allowed else "failed",
            matches or "no matching TCP listener", f"listening on {bind}", "info" if allowed else "critical",
            "Expected listener found." if allowed else "Expected TCP listener was not found.",
            None if allowed else f"Check the approved {name.lower()} binding and service state.", duration))
    pg = [item for item in listeners if item["address"].endswith(":5432")]
    checks.append(check("PostgreSQL TCP listener", "Network", "passed" if pg else "warning",
        pg or "No TCP listener on 5432", "TCP listener if PostgreSQL is configured for TCP; Unix sockets are valid",
        "info" if pg else "warning", "TCP listener found." if pg else "No default-port PostgreSQL TCP listener found; database connectivity is checked separately.",
        None if pg else "Confirm the configured PostgreSQL transport; do not change a valid Unix-socket configuration."))
    return listeners


def collect_logs(service: str | None) -> tuple[list[dict], list[dict]]:
    logs: list[dict] = []
    log_checks: list[dict] = []
    sources: list[tuple[str, list[str] | None]] = [
        ("backend", [COMMANDS["journalctl"], "-u", service, "-n", str(MAX_LOG_LINES), "--no-pager", "-o", "json"] if service else None),
        ("nginx_error", None), ("nginx_access", None),
        ("postgresql", [COMMANDS["journalctl"], "-u", "postgresql", "-n", str(MAX_LOG_LINES), "--no-pager", "-o", "json"]),
    ]
    for source, args in sources:
        if source in ("nginx_error", "nginx_access"):
            path = Path(f"/var/log/nginx/efm-fir-{source.removeprefix('nginx_')}.log")
            if not path.is_file():
                log_checks.append(check(f"{source} logs", "Logs", "warning", "dedicated log file not configured",
                    "dedicated EFM-FIR-only log source", "warning",
                    "EFM-FIR-specific Nginx log file is not configured; shared logs are intentionally not exposed.",
                    "Ask the Nginx administrator to configure dedicated EFM-FIR access/error log files."))
                continue
            code, output, duration, error = run(["/usr/bin/tail", "-n", str(MAX_LOG_LINES), str(path)], timeout=10)
            if error or code != 0:
                log_checks.append(check(f"{source} logs", "Logs", "warning", error or "unavailable", "read-only access", "warning",
                    "The diagnostic script cannot read the dedicated EFM-FIR Nginx log file.",
                    "Review the approved log file permissions."))
                continue
            raw = output.splitlines()
            for line in raw:
                level = "error" if source == "nginx_error" else "info"
                stamp = now()
                if source == "nginx_access":
                    match = re.search(r'"\s+(\d{3})\s', line)
                    status_code = int(match.group(1)) if match else None
                    if status_code is not None and status_code >= 500:
                        level = "error"
                    elif status_code is not None and status_code >= 400:
                        level = "warning"
                    time_match = re.search(r"\[(\d{2}/[A-Za-z]{3}/\d{4}:\d{2}:\d{2}:\d{2} [+-]\d{4})\]", line)
                else:
                    time_match = re.search(r"^(\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2})", line)
                if time_match:
                    try:
                        fmt = "%d/%b/%Y:%H:%M:%S %z" if source == "nginx_access" else "%Y/%m/%d %H:%M:%S"
                        parsed = datetime.strptime(time_match.group(1), fmt)
                        if parsed.tzinfo is None:
                            # Nginx error logs omit an offset and use the server's
                            # local timezone; astimezone() applies that host zone.
                            parsed = parsed.astimezone()
                        stamp = parsed.astimezone(timezone.utc).isoformat()
                    except ValueError:
                        pass
                # Access-log request targets may contain customer or account data. Keep
                # the operational outcome and timestamp, never the raw URI or address.
                message = (f"HTTP {status_code} access record (request details withheld)"
                           if source == "nginx_access" and status_code is not None
                           else "Nginx access record (request details withheld)"
                           if source == "nginx_access" else safe_message(line))
                logs.append({"source": source, "timestamp": stamp, "level": level, "message": message})
            log_checks.append(check(f"{source} logs", "Logs", "passed", len(raw), f"up to {MAX_LOG_LINES} recent lines",
                                    "info", "Dedicated EFM-FIR log source read.", duration_ms=duration))
            continue
        if not args:
            log_checks.append(check(f"{source} logs", "Logs", "warning", "source unavailable", "log source readable", "warning",
                                    "The EFM-FIR service unit is not loaded; its logs are unavailable."))
            continue
        code, output, duration, error = run(args, timeout=10)
        if error:
            log_checks.append(check(f"{source} logs", "Logs", "warning", error, "log source readable", "warning", error,
                                    "Check journal permissions and service unit names."))
            continue
        count = 0
        for raw in output.splitlines():
            try:
                entry = json.loads(raw)
            except json.JSONDecodeError:
                continue
            message = str(entry.get("MESSAGE", ""))
            # PostgreSQL's system journal can be shared by multiple databases. Only
            # expose records that identify EFM-FIR or its dedicated database/role.
            if source == "postgresql" and not re.search(r"(?i)efm[-_ ]?fir", message):
                continue
            priority = str(entry.get("PRIORITY", "6"))
            level = "error" if priority in ("0", "1", "2", "3") else "warning" if priority == "4" else "info"
            try:
                stamp = datetime.fromtimestamp(int(entry.get("__REALTIME_TIMESTAMP", "0")) / 1_000_000, timezone.utc).isoformat()
            except (ValueError, OSError):
                stamp = now()
            logs.append({"source": source, "timestamp": stamp, "level": level, "message": safe_message(message)})
            count += 1
        log_checks.append(check(f"{source} logs", "Logs", "passed", count, f"up to {MAX_LOG_LINES} relevant lines",
                                "info", "Relevant log records collected without reading environment files.", duration_ms=duration))
    return logs, log_checks


def add_revision_check(checks: list[dict], revision_path: Path = REVISION_FILE) -> str:
    """Read the deployment-generated commit SHA without relying on a .git directory."""
    revision = "not available"
    try:
        candidate = revision_path.read_text(encoding="ascii").strip()
        if re.fullmatch(r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})", candidate):
            revision = candidate.lower()
    except (OSError, UnicodeError):
        pass
    revision_available = revision != "not available"
    checks.append(check("Application source revision", "Configuration",
        "passed" if revision_available else "unknown", revision,
        "full Git commit SHA in the release metadata file", "info" if revision_available else "warning",
        "Deployment revision read from fixed release metadata." if revision_available
        else "A valid deployment revision file is not available; application health is evaluated separately.",
        None if revision_available else "Write the full build commit SHA to the documented release metadata file."))
    return revision


def main() -> int:
    started_at = now()
    started = time.monotonic()
    checks: list[dict] = []
    unit, _ = app_service()
    add_sudo_compatibility_check(checks, unit)
    add_service_user_check(checks, unit)
    app_ok, _ = add_command_check(checks, "EFM-FIR backend service", "Application services",
        [COMMANDS["systemctl"], "is-active", unit or APP_SERVICE_CANDIDATES[0]], "active",
        "Check the EFM-FIR systemd service and recent service logs.", success_text=f"{unit} active" if unit else None)
    add_command_check(checks, "Nginx service", "Application services",
        [COMMANDS["systemctl"], "is-active", "nginx.service"], "active", "Check the Nginx service.")
    add_command_check(checks, "PostgreSQL service", "Application services",
        [COMMANDS["systemctl"], "is-active", "postgresql.service"], "active",
        "Check PostgreSQL service and the configured cluster.")

    http_check(checks, "Backend liveness endpoint", "Application connectivity", "http://127.0.0.1:8000/api/health", 200,
               "Check the FastAPI process and loopback binding.")
    http_check(checks, "Backend database readiness", "Application connectivity", "http://127.0.0.1:8000/api/health/db", 200,
               "Check application-to-PostgreSQL connectivity and runtime credentials.")
    http_check(checks, "Frontend HTTP response", "Application connectivity", "http://172.16.23.22:8081/", 200,
               "Check the EFM-FIR Nginx listener and frontend document root.")
    http_check(checks, "Nginx-to-backend API route", "Application connectivity", "http://172.16.23.22:8081/api/health", 200,
               "Check the approved Nginx API proxy route to the backend.")

    add_resource_checks(checks)
    listeners = add_listener_checks(checks)

    release_link = Path("/opt/efm-fir/current")
    try:
        release_target = str(release_link.resolve(strict=True))
        release_name = Path(release_target).name
        checks.append(check("Active application release", "Configuration", "passed", release_name,
                            "active release symlink resolves", "info", "Active release identified from the current symlink."))
    except OSError:
        release_target, release_name = None, "unavailable"
        checks.append(check("Active application release", "Configuration", "failed", "release symlink unavailable",
                            "/opt/efm-fir/current resolves to an active release", "critical",
                            "The documented active release path could not be resolved.", "Verify the approved release symlink."))

    revision = add_revision_check(checks)

    unit_path = None
    if unit:
        _, fragment_path, _, _ = run([COMMANDS["systemctl"], "show", "--property=FragmentPath", "--value", unit])
        if fragment_path.startswith(("/etc/systemd/system/", "/lib/systemd/system/", "/usr/lib/systemd/system/")):
            unit_path = fragment_path
    config_items = (("Runtime environment file", "/etc/efm-fir/runtime.env"),
                    ("EFM-FIR backend directory", "/opt/efm-fir/current/backend/app/main.py"),
                    ("Frontend document root", "/var/www/efm-fir/index.html"))
    if unit_path:
        config_items += (("EFM-FIR systemd unit file", unit_path),)
    else:
        checks.append(check("EFM-FIR systemd unit file", "Configuration", "warning", "fragment path unavailable",
                            "installed EFM-FIR unit file", "warning",
                            "systemd did not return an EFM-FIR service fragment path.",
                            "Confirm the installed EFM-FIR systemd unit."))
    for name, file_path in config_items:
        exists = Path(file_path).exists()
        checks.append(check(name, "Configuration", "passed" if exists else "failed", "present" if exists else "missing",
                            "required path present", "info" if exists else "critical",
                            "Path presence checked; file contents are never read." if exists else "Required deployment path is absent.",
                            None if exists else "Ask the application administrator to verify the approved deployment layout."))
    for label, path, user in (("Backend files readable by efmfir", "/opt/efm-fir/current/backend/app/main.py", "efmfir"),
                              ("Frontend files readable by www-data", "/var/www/efm-fir/index.html", "www-data")):
        code, output, duration, error = run([COMMANDS["runuser"], "-u", user, "--", "/usr/bin/test", "-r", path])
        ok = code == 0 and not error
        checks.append(check(label, "Configuration", "passed" if ok else "warning", "readable" if ok else error or "not readable",
                            f"readable by {user}", "info" if ok else "warning",
                            "Read permission checked without reading file contents." if ok else "The configured service account cannot read the expected application file.",
                            None if ok else "Review ownership and read permissions for the approved deployment directory.", duration))

    logs, log_checks = collect_logs(unit)
    checks.extend(log_checks)
    passed = sum(c["status"] == "passed" for c in checks)
    warnings = sum(c["status"] in ("warning", "unknown") for c in checks)
    failed = sum(c["status"] == "failed" for c in checks)
    overall = "Critical" if failed else "Warning" if warnings else "Healthy"
    if not passed and not failed and checks:
        overall = "Unknown"
    # Log a bounded summary to journald/syslog; never log check output or log lines.
    run([COMMANDS["logger"], "-t", "efm-fir-diagnostics", "--", f"check_complete status={overall} passed={passed} warnings={warnings} failed={failed}"])
    report = {"started_at": started_at, "completed_at": now(), "duration_ms": int((time.monotonic() - started) * 1000),
              "overall_status": overall, "passed_count": passed, "warning_count": warnings, "failed_count": failed,
              "checks": checks, "logs": logs, "listener_summary": listeners, "release": release_name,
              "revision": revision}
    print(json.dumps(report, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
