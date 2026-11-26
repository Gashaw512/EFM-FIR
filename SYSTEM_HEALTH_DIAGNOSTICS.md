# EFM-FIR System Health & Diagnostics

## Scope and current status

System Status is an administrator-only, read-only operational diagnostic for EFM-FIR and its Linux host. The browser requests a backend run; it never executes checks on the workstation. The backend invokes one fixed root-owned script with no user-controlled arguments. The page shows the saved report, per-check results, bounded log excerpts and prior runs.

The feature requires Alembic revision `0008` and Linux host installation. Source implementation and automated tests do not mean it is deployed or verified on `wb-froud-vm1`. Do not install or migrate the UAT host without the normal change approval.

## Authorization and data handling

- Permission: `system.health.manage`, granted by the application role catalog only to **System Administrator**.
- Backend endpoints enforce the permission independently of the frontend route.
- A run is audited with actor, outcome and counts. Log viewing is separately audited without copying log contents into the audit record.
- Check history and captured log excerpts are retained for 90 days; expired snapshots are removed on the next successful run and the purge count is audited.
- The script does not read environment files, print database URLs, change configuration, restart services, alter the firewall, or access incident tables.
- Nginx logs are read only from dedicated EFM-FIR log paths. It deliberately does not fall back to shared host logs. PostgreSQL journal entries are filtered to EFM-FIR/database markers. Common credential, token, email, phone/account-like values are redacted before storage.
- The PostgreSQL readiness check is authoritative for application connectivity. A Unix-socket connection is reported as such; absence of a TCP listener is not treated as failure for a socket-configured database.

## Deployment prerequisites

The repository describes `/opt/efm-fir/current`, `/opt/efm-fir/releases`, `/var/www/efm-fir`, application account `efmfir`, and an `efm-fir-api.service` unit. The supplied server inventory names `efm-fir.service`. The script probes only these two fixed EFM-FIR unit names and records the installed one. Confirm the live service name, application account, Nginx server block and database connection method with the server owner before installation; this repository cannot establish current live configuration.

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

Revision `0008` adds `system_health_runs` and grants `system.health.manage` to the existing System Administrator role when that role is present. The table contains diagnostic snapshots only; no incident records are modified. The revision is forward-only because run history and audit evidence must not be silently removed.

On an approved release, first verify backup, target database identity, current revision and migration privileges using the deployment runbook. Test `0008` on a disposable PostgreSQL database matching the target major version before applying it to UAT. Apply the approved migration using the migrator role, then deploy the matching application release and seed/sync the existing RBAC catalog if that is part of the approved release procedure. Do not use the runtime role for migrations.

Frontend/backend release procedure remains the existing EFM-FIR procedure. No live UAT deployment was performed as part of this change.

## Verification commands on the host

Direct script check (run only after approved installation):

```bash
sudo /usr/local/libexec/efm-fir-diagnostics | python3 -m json.tool
sudo -u efmfir sudo -n /usr/local/libexec/efm-fir-diagnostics | python3 -m json.tool
```

The application invocation must use no script arguments. Verify its API through an authenticated System Administrator session:

```text
GET  /api/admin/system-health
POST /api/admin/system-health/run
GET  /api/admin/system-health/history?page=1&page_size=20
GET  /api/admin/system-health/logs?source=backend&level=error&since_minutes=1440&limit=50
```

Confirm that a non-administrator gets HTTP 403 on all four endpoints. Confirm a socket-configured PostgreSQL connection is described as Unix socket without a false TCP failure. Review redaction and dedicated Nginx log paths before authorizing operational use.

## Rollback / disable

1. To disable root diagnostics immediately, remove only `/etc/sudoers.d/efm-fir-diagnostics` through the approved host change process and validate sudoers. The UI/API then records a non-sensitive `Unknown` result if invoked.
2. A prior application release can ignore the additive table and permission; follow the normal release rollback compatibility checks. Do not downgrade revision `0008` or drop `system_health_runs`.
3. Retain diagnostic history and audit records under the approved retention policy. Do not delete them as part of application rollback.
4. If dedicated Nginx log directives were added, revert them only through an approved Nginx change and preserve existing logs per the bank's retention rules.

## Verification limitations

Local tests can verify API authorization, fixed command invocation, result persistence, filters and failure handling. Only a Linux host with the approved script installation, sudoers rule, actual EFM-FIR services, dedicated Nginx logs and target PostgreSQL transport can verify the operational checks. This change does not access the deployment server, install sudoers, configure Nginx, or run migration `0008` on UAT.
