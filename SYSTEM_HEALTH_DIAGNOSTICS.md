# EFM-FIR System Health & Diagnostics

## Scope and current status

System Status is an administrator-only, read-only operational diagnostic for EFM-FIR and its Linux host. The browser requests a backend run; it never executes checks on the workstation. The backend invokes one fixed root-owned script with no user-controlled arguments. The page shows the saved report, per-check results, bounded log excerpts and prior runs.

The feature requires Alembic revision `0008` and Linux host installation. Revision `0008` is already applied to the current UAT database; this integration correction requires **no migration**. Source implementation and automated tests do not mean the correction is deployed or verified on `wb-froud-vm1`.

## Authorization and data handling

- Permission: `system.health.manage`, granted by the application role catalog only to **System Administrator**.
- Backend endpoints enforce the permission independently of the frontend route.
- A run is audited with actor, outcome and counts. Log viewing is separately audited without copying log contents into the audit record.
- Check history and captured log excerpts are retained for 90 days; expired snapshots are removed on the next successful run and the purge count is audited.
- The script does not read environment files, print database URLs, change configuration, restart services, alter the firewall, or access incident tables.
- Nginx logs are read only from dedicated EFM-FIR log paths. It deliberately does not fall back to shared host logs. PostgreSQL journal entries are filtered to EFM-FIR/database markers. Common credential, token, email, phone/account-like values are redacted before storage.
- The PostgreSQL readiness check is authoritative for application connectivity. A Unix-socket connection is reported as such; absence of a TCP listener is not treated as failure for a socket-configured database.

## Deployment prerequisites

The UAT details supplied for this integration are `/opt/efm-fir/current`, release `/opt/efm-fir/releases/20261126-1`, `/var/www/efm-fir`, application account `efmfir`, service `efm-fir.service`, and runtime file `/etc/efm-fir/runtime.env`. The script probes only the fixed EFM-FIR service names `efm-fir.service` and `efm-fir-api.service`. Confirm the current service properties with the server owner before changing them; this repository does not connect to the host.

The backend expects the script at `/usr/local/libexec/efm-fir-diagnostics`. Install a reviewed release copy as root, not as a writable application file:

```bash
sudo install -d -o root -g root -m 0755 /usr/local/libexec
sudo install -o root -g root -m 0750 \
  /opt/efm-fir/current/backend/scripts/efm_fir_diagnostics.py \
  /usr/local/libexec/efm-fir-diagnostics
sudo chown root:root /usr/local/libexec/efm-fir-diagnostics
sudo chmod 0750 /usr/local/libexec/efm-fir-diagnostics
```

Review the executable path and interpreter (`/usr/bin/python3`) on the target first. Do not edit the installed script in place; deploy a reviewed release version.

### Restricted sudoers rule

Create `/etc/sudoers.d/efm-fir-diagnostics` with `visudo`. The empty argument string is intentional: it restricts this command to invocation with **no arguments**. Confirm the Linux application account first; `efmfir` below matches the repository deployment manual.

```sudoers
efmfir ALL=(root) NOPASSWD: /usr/local/libexec/efm-fir-diagnostics ""
```

Validate it and verify that the application account has no other sudo grants:

```bash
sudo visudo -cf /etc/sudoers.d/efm-fir-diagnostics
sudo -l -U efmfir
```

Do not grant unrestricted sudo, wildcards, a shell, or arguments to the application account. `sudo -l -U efmfir` should show this one script only.

The script writes only a short summary to the system journal under tag `efm-fir-diagnostics`. It reads at most 200 records per supported source. If the host uses logrotate or another journal configuration, verify that retained history meets the bank's operational policy.

### Dedicated Nginx logs

To avoid exposing other sites' requests on a shared Nginx host, configure the EFM-FIR `server` block to use dedicated paths (only after Nginx owner approval):

```nginx
access_log /var/log/nginx/efm-fir-access.log;
error_log  /var/log/nginx/efm-fir-error.log warn;
```

The diagnostic reads only those two files, tails at most 200 lines, and never reads `/var/log/nginx/access.log` or `/var/log/nginx/error.log`. Validate the Nginx configuration and log rotation with the server owner before applying any change.

## Migration and application release

Revision `0008` added `system_health_runs` and grants `system.health.manage` to the existing System Administrator role when that role is present. It has already been applied to the current UAT database. This correction changes no schema and must not rerun or recreate revision `0008`. For a different environment that has not applied it, follow the approved database release runbook and use the migrator role only.

Frontend/backend release procedure remains the existing EFM-FIR procedure. No live UAT deployment was performed as part of this change.

## Verification commands on the host

Direct script check (run only after approved installation):

```bash
sudo /usr/local/libexec/efm-fir-diagnostics | python3 -m json.tool
sudo -u efmfir sudo -n -- /usr/local/libexec/efm-fir-diagnostics | python3 -m json.tool
```

The application invocation must use no script arguments. Verify its API through an authenticated System Administrator session:

```text
GET  /api/admin/system-health
POST /api/admin/system-health/run
GET  /api/admin/system-health/history?page=1&page_size=20
GET  /api/admin/system-health/logs?source=backend&level=error&since_minutes=1440&limit=50
```

Confirm that a non-administrator gets HTTP 403 on all four endpoints. Both local TCP and Unix-socket connections are valid when the backend readiness check succeeds. A TCP label by itself is not a failure; the actual `/api/health/db` result determines connectivity. Access log request paths and client addresses are withheld from displayed log lines.

## UAT integration correction (requires approved deployment)

The API invokes the script with the fixed command `/usr/bin/sudo -n -- /usr/local/libexec/efm-fir-diagnostics`, no shell and no user-supplied arguments. The calling identity is the systemd service account (`efmfir`). A successful shell test under `sudo -u efmfir` does not prove a systemd process can make the same privilege transition.

The repository's UAT systemd examples set `NoNewPrivileges=true`. That systemd setting prevents a child `sudo` process from gaining root through its setuid transition, even when the exact sudoers rule works in a normal shell. This is the leading explanation for “manual command succeeds, API runner returns Unknown”; verify it on UAT before changing the unit. A separate reporting defect also labeled the database readiness as failed when the runner had returned no readiness result; this now reports Unknown and explains that no check result was received. Local TCP is considered valid when readiness succeeds.

```bash
sudo systemctl show efm-fir.service -p User -p NoNewPrivileges -p RestrictSUIDSGID
sudo -l -U efmfir
sudo -u efmfir sudo -n -- /usr/local/libexec/efm-fir-diagnostics | python3 -m json.tool
```

If the service reports `NoNewPrivileges=yes`, security and system owners must approve the trade-off before applying a unit drop-in. Keep the sudoers entry restricted to the one root-owned script with no arguments; do not add general commands or a shell. The minimum unit override is:

```ini
[Service]
NoNewPrivileges=false
```

Apply only through the approved change window, then verify the effective unit and restart the service:

```bash
sudo systemctl daemon-reload
sudo systemctl show efm-fir.service -p User -p NoNewPrivileges
sudo systemctl restart efm-fir.service
sudo systemctl is-active efm-fir.service
```

This relaxes one systemd hardening control for the service process tree so its existing exact sudoers grant can work. It does **not** broaden sudoers, but it requires explicit security approval. If that trade-off is not accepted, use a separately reviewed privileged helper design rather than weakening the sudo command restriction.

The backend allows up to 120 seconds for a full run; the browser waits up to 130 seconds. If the Nginx API proxy currently uses a shorter timeout, configure `proxy_read_timeout 125s;` for the EFM-FIR API location through the approved Nginx change process. Do not change the UAT configuration as part of source verification.

### Deployment-generated Git revision

The diagnostic reads only `/opt/efm-fir/current/.efm-fir-revision`; it does not assume that the release bundle contains `.git`. Populate the file in each new immutable release using the full commit SHA from the approved build manifest (40-character SHA-1 or 64-character SHA-256):

```bash
printf '%s\n' '<full approved Git commit SHA>' | sudo tee /opt/efm-fir/releases/20261126-1/.efm-fir-revision >/dev/null
sudo chown root:root /opt/efm-fir/releases/20261126-1/.efm-fir-revision
sudo chmod 0644 /opt/efm-fir/releases/20261126-1/.efm-fir-revision
```

Replace the placeholder with the commit recorded by the build/release process. An absent or invalid file is reported as an **Unknown revision warning**, not as failed application health. Running the script manually does not create an application history record; only the authenticated API run persists a report and audit event.

### Frontend/API synchronization

The shared API client has a 15-second default timeout, which is too short for a full server diagnostic. The health-run request now uses 130 seconds while all other API requests keep the normal timeout. A valid response refreshes latest report and history; errors/timeouts also trigger a persisted-state refresh, but malformed response bodies do not replace the last valid report. A 429 response includes `Retry-After` and the page displays a temporary retry countdown rather than repeatedly resubmitting during the rate window.

Nginx access-log entries are summarized as status and timestamp only; raw paths, query parameters and client addresses are not returned. Error log request clauses are redacted. Missing dedicated files remain a warning, while empty dedicated files are a successful read with zero captured lines. Shared host logs are never used as fallback.

## Rollback / disable

1. To disable root diagnostics immediately, remove only `/etc/sudoers.d/efm-fir-diagnostics` through the approved host change process and validate sudoers. The UI/API then records a non-sensitive `Unknown` result if invoked.
2. A prior application release can ignore the additive table and permission; follow the normal release rollback compatibility checks. Do not downgrade revision `0008` or drop `system_health_runs`.
3. Retain diagnostic history and audit records under the approved retention policy. Do not delete them as part of application rollback.
4. If dedicated Nginx log directives were added, revert them only through an approved Nginx change and preserve existing logs per the bank's retention rules.

## Verification limitations

Local tests can verify API authorization, fixed command invocation, result persistence, filters, transport mapping, log redaction and failure handling. The `NoNewPrivileges` explanation is based on the repository's systemd template and must be confirmed against the live effective unit. Only the Linux host can verify systemd privilege transitions, actual services, dedicated logs and PostgreSQL connectivity. This source change does not access the deployment server, alter sudoers/systemd/Nginx, restart services, or rerun migration `0008`.
