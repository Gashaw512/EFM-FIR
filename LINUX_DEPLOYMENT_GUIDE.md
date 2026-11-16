# EFM-FIR Linux Deployment Guide

**Purpose:** a step-by-step, maintainable deployment pattern for the existing EFM-FIR application on an internal Linux server. It uses the current FastAPI, PostgreSQL, Alembic and React/Vite stack.

**Deployment status:** this guide is not a production approval. Complete bank security, architecture, privacy, records-retention, UAT, backup/recovery and operational approvals first. Use synthetic data until the bank authorizes live records. Do not expose a development server to the bank network.

## 1. Recommended deployment shape

Use one internal Linux application host (or approved equivalent) with:

- PostgreSQL on an approved database host or local protected service.
- FastAPI managed by `systemd`, listening only on `127.0.0.1:8000`.
- Nginx or the bank's approved reverse proxy serving the built React files and forwarding `/api/` to FastAPI.
- HTTPS from the user's browser to the approved reverse proxy. Keep the API and database off public interfaces.
- A bank-approved secrets service for database credentials, JWT signing, field encryption and HMAC lookup keys.

For a more resilient installation, use separate application and PostgreSQL hosts, internal load balancing, monitored backups and a tested recovery environment. Do not add containers or orchestration solely for this deployment if the bank does not already operate them.

## 2. Choose the deployment method

### Preferred: build elsewhere, deploy artifacts to a network-restricted server

The production server does not need internet access. Build and verify a release on an approved build workstation or internal build server, then transfer it through the bank's controlled artifact process.

The release bundle should contain:

```text
release/
  backend/                 # application source, migrations, scripts, requirements.txt
  frontend/dist/           # output of the verified production build
  python-wheelhouse/        # approved Python wheels for target Linux/Python/architecture
  RELEASE-MANIFEST.txt     # release ID, source revision, tool versions, package versions
  SHA256SUMS                # checksums for the transferred files
```

Build the frontend on the approved build machine using the repository lockfile:

```bash
cd frontend
npm ci
VITE_API_BASE_URL=/api npm run build
```

The API base path is same-origin `/api`; the production server does not need Node.js to serve the frontend. Confirm the build succeeds before packaging. Preserve the official owner-supplied logo if present; do not substitute artwork.

Prepare backend wheels on a controlled Linux build machine matching the target CPU architecture and Python minor version. Use the approved dependency source or bank mirror:

```bash
cd backend
python3 -m pip download --only-binary=:all: --dest ../python-wheelhouse -r requirements.txt
```

If a dependency has no compatible wheel, stop and prepare an approved compatible package in the build environment; do not fetch code from an unapproved source on the server. The repository currently has version ranges rather than a fully pinned Python lockfile. Record the exact selected package versions in the release manifest and have them scanned/approved before production. Keep a copy of every approved release bundle for rollback.

Create checksums and verify them after transfer:

```bash
find release -type f -print0 | sort -z | xargs -0 sha256sum > release/SHA256SUMS
sha256sum -c release/SHA256SUMS
```

Do not include `.env` files, `.env.uat`, real banking records, developer databases, test data, `.git`, `node_modules`, or unreviewed local files in the bundle.

### If the build environment is also offline

Use the bank's internal Python/npm/OS package mirrors or an approved offline transfer process. Stage packages for the same Linux distribution, CPU architecture, Python version and Node version used by the build host. For frontend builds, populate the npm cache or internal registry before disconnecting, then test with `npm ci --offline`; a prebuilt, verified `frontend/dist` remains the simpler production-server option. For Linux packages such as Nginx, Python and PostgreSQL client tools, use the bank's offline OS repository or a signed package bundle with all dependencies. Do not use random USB media or manually download packages from unapproved sources.

## 3. Confirm the target before changing it

Have the release owner and DBA confirm the Linux host, DNS name, database server, database name, current Alembic revision, data classification, support owner, backup owner and change ticket. Keep this evidence with the release record.

The known local repository migration graph ends at `0005`, but the target server can be at a different revision. Never infer its state from a developer machine. Before any migration, query the intended target with the migration account and confirm the database identity and current revision. Do not run the automated test suite against this database: the test harness drops and rebuilds its test schema.

If PostgreSQL already contains records, do not recreate the database, drop tables, truncate data, or run a demo seed. If this is a new, formally approved empty production database, the DBA may create it as part of the change. A target with unexpected tables, records, or revision is a stop condition for DBA review.

## 4. Prepare Linux accounts and directories

Use a bank-supported, patched Linux distribution and approved OS packages. Example commands below assume a Debian/Ubuntu-style host and must be adapted to the bank's package repository and baseline:

```bash
sudo apt update
sudo apt install nginx python3 python3-venv python3-pip postgresql-client
sudo adduser --system --group --home /var/lib/efm-fir efmfir
sudo install -d -o root -g efmfir -m 0750 /opt/efm-fir/releases
sudo install -d -o root -g efmfir -m 0750 /etc/efm-fir
sudo install -d -o efmfir -g efmfir -m 0750 /var/lib/efm-fir
```

PostgreSQL server installation and patching should normally be owned by the bank DBA team. Do not expose its port beyond approved application hosts. Configure time synchronization, disk encryption, firewall rules, endpoint protection and monitoring using bank standards.

Copy each verified bundle into a new immutable release directory, for example `/opt/efm-fir/releases/2026-11-16.1`. Keep the previous release. Make application files root-owned and readable by `efmfir`; grant the service account write access only to directories it genuinely needs. The current app is not configured to store uploaded files locally.

## 5. Configure PostgreSQL roles and database access

Ask the DBA to create or verify:

- A database owned by a restricted migration role (for example, `efmfir_migrator`).
- A separate runtime login (for example, `efmfir_app`) with `CONNECT`, schema `USAGE`, and only the table/sequence DML privileges required by the application.
- Network rules allowing connections only from approved application hosts, with TLS where traffic crosses host boundaries.
- Encrypted, monitored backups and a rehearsed restore procedure.

For a formally approved new database, the DBA can create the roles/database using their normal secure process. Set role passwords using a protected prompt or secret-management tool; do not put passwords in SQL scripts, shell command arguments, tickets or source control. The runtime application must not own the database or have schema-alteration privileges. Grant future table privileges to the runtime role for objects created by the migration role.

Use a SQLAlchemy URL in the form `postgresql+psycopg://...` for `DATABASE_URL`. URL-encode special characters in credentials, or use the bank's approved secret/configuration mechanism to construct the URL. Do not print the URL in logs or troubleshooting output.

## 6. Install the backend from the offline bundle

On the application host, create a virtual environment for the new release and install only from the transferred wheelhouse:

```bash
cd /opt/efm-fir/releases/2026-11-16.1/backend
python3 -m venv .venv
.venv/bin/python -m pip install --no-index --find-links /opt/efm-fir/releases/2026-11-16.1/python-wheelhouse -r requirements.txt
.venv/bin/python -m compileall -q app migrations scripts
```

If installation says a dependency is missing, stop and rebuild the approved bundle; do not point the production host at the public internet. Keep the virtual environment within its release directory so an application rollback uses the matching code and dependencies.

## 7. Configure production secrets and settings

Provision secrets through the bank-approved vault/KMS/HSM or deployment secret service. At minimum, configure:

| Setting | Production handling |
|---|---|
| `DATABASE_URL` | Runtime database account only; migration credentials must be separate. |
| `JWT_SECRET` | High-entropy, bank-managed signing secret; do not reuse a development/UAT value. |
| `FIELD_ENCRYPTION_KEY` | Stable key compatible with the app's Fernet field encryption. Back it up securely; losing it can make protected fields unreadable. |
| `HMAC_LOOKUP_KEY` | Separate stable high-entropy lookup key. Losing/changing it breaks exact protected-value lookup continuity. |
| `APP_ENV` | Set to `production`. This disables interactive API documentation in the current app. |
| `CORS_ORIGINS` | Exact browser origin(s), such as `https://efm-fir.internal.bank`; no wildcard. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Set to the approved session policy. |
| `INCIDENT_ID_PREFIX` and sequence digits | Confirm the bank-approved incident ID convention before use. |

The current app has no key version/rotation workflow. Keep encryption and HMAC keys stable across releases, restrict access, and test protected-field recovery before changing a key. Do not copy local UAT keys to production.

For a simple systemd environment file, the bank's secret deployment process may provision `/etc/efm-fir/runtime.env` with systemd-compatible `KEY=value` entries. Set it to `root:efmfir`, mode `0640`; ensure only root and the service group can read it. Do not put secrets in a world-readable `.env`, shell history, the release bundle or a build artifact. Do not display the file when troubleshooting.

Set nonsecret values, for example:

```text
APP_NAME=EFM-FIR
APP_ENV=production
ACCESS_TOKEN_EXPIRE_MINUTES=30
INCIDENT_ID_PREFIX=<approved-prefix>
INCIDENT_ID_SEQ_DIGITS=<approved-number-of-digits>
CORS_ORIGINS=https://efm-fir.internal.bank
```

Supply the secret values through the approved secure process, not by copying these placeholders literally. The API uses `/api`; keep `VITE_API_BASE_URL=/api` in the frontend build.

## 8. Review and apply database migrations

Do this only during an approved change window with the DBA and application owner:

1. Verify the target host/database and migration revision again.
2. Take a database backup and verify that it is readable; confirm the restore point and recovery owner.
3. Review the new migration file and generated SQL. Do not edit migrations `0001`–`0005` or run `alembic downgrade` as a production rollback.
4. Compare the database's current revision with the release's expected revision. If already at `head`, do not rerun or reset anything. If it is behind, apply only the reviewed forward migration using the migration account.
5. Check `alembic current`, application health, reference rows, and agreed synthetic/approved record counts after the change.

Typical commands run from the release's `backend/` directory, with the migration URL securely injected for this one operation. Have the bank-approved secret tool create and populate `/run/efm-fir-migration.env` as a root-owned, mode `0600` file containing only the migration `DATABASE_URL`. Do not type credentials into a shell or command line.

```bash
sudo bash -c 'set -e; set -a; . /run/efm-fir-migration.env; set +a; cd /opt/efm-fir/current/backend; .venv/bin/alembic heads; .venv/bin/alembic current'
# Only after backup, review, and change approval:
sudo bash -c 'set -e; set -a; . /run/efm-fir-migration.env; set +a; cd /opt/efm-fir/current/backend; .venv/bin/alembic upgrade head; .venv/bin/alembic current'
sudo rm -f /run/efm-fir-migration.env
```

Remove the temporary file after the migration check/change. If the bank's secret tooling can inject environment variables directly into a protected release job, use that instead. The commands above illustrate the sequence; use the bank's approved secret-handling and change-control process.

Do not put the migration URL in command arguments. Do not automatically migrate from application startup. Migration `0005` is forward-only; recovery from a failed or incompatible migration requires the bank's verified restore procedure or a reviewed corrective forward migration. A restore can discard writes after its backup point and requires explicit incident/change management.

The repository's `seed_reference_data.py` is idempotent but contains default reference labels, a placeholder incident ID format, and a `Clari5 Identified` source label. It does not integrate with Clari5, but the bank must approve the actual reference values and ID convention. Review the script and target contents first; run it only if the approved production reference-data plan calls for it. Do not use the UAT seed script in production.

Bootstrap the first System Administrator only after the schema and approved reference data are ready. The script prompts for a password without echo and refuses an additional active administrator by default. Use the secure environment-file injection mechanism for DB settings; do not put the administrator password in shell history or a command argument. Create named accounts for other personnel through the approved user-administration process.

For example, with runtime DB settings in the protected systemd environment file:

```bash
sudo -u efmfir bash -c 'set -a; . /etc/efm-fir/runtime.env; set +a; cd /opt/efm-fir/current/backend; exec .venv/bin/python -m scripts.create_admin --username <approved-admin-name> --full-name "<approved full name>"'
```

The command prompts interactively for the administrator password. Do not use `EFM_ADMIN_PASSWORD` in shell history or place it in the command line.

## 9. Configure systemd for FastAPI

Create `/etc/systemd/system/efm-fir-api.service` (adjust the release path):

```ini
[Unit]
Description=EFM-FIR API
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=efmfir
Group=efmfir
WorkingDirectory=/opt/efm-fir/current/backend
EnvironmentFile=/etc/efm-fir/runtime.env
ExecStart=/opt/efm-fir/current/backend/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 2
Restart=on-failure
RestartSec=5
TimeoutStopSec=30
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
ProtectHome=true
ProtectSystem=strict
ProtectKernelTunables=true
ProtectControlGroups=true

[Install]
WantedBy=multi-user.target
```

Start with a modest worker count and tune only after measuring CPU, memory, database connection limits and request load. Confirm the service can read its release and secret file and can connect to PostgreSQL. The process must remain bound to loopback; do not use `--reload`.

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now efm-fir-api
sudo systemctl status efm-fir-api --no-pager
sudo journalctl -u efm-fir-api -n 100 --no-pager
```

Review logs for accidental sensitive values before forwarding them. Never add request-body logging or log tokens, passwords, full account numbers, customer identifiers, encryption keys or database URLs.

## 10. Configure the internal reverse proxy

Point the bank DNS name to the approved internal web tier. Terminate TLS using the bank's certificate and TLS policy. An Nginx server block should serve the `frontend/dist` directory, forward API requests to loopback, and provide React Router fallback. Illustrative locations:

```nginx
root /opt/efm-fir/current/frontend/dist;
index index.html;

location /api/ {
    proxy_pass http://127.0.0.1:8000;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_read_timeout 60s;
}

location / {
    try_files $uri $uri/ /index.html;
}
```

Use approved TLS configuration and security headers; test Content Security Policy in report-only mode before enforcing it. Limit health endpoints and administrative access to approved internal networks/monitoring. Apply upload-size limits appropriate to the approved historical import template. Do not expose ports `5173` (Vite), `8000` (FastAPI), or `5432` (PostgreSQL) to user networks.

Validate the proxy configuration before reload:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

## 11. Start the release and verify it

Use an immutable release directory. After configuration and migration approval, point `/opt/efm-fir/current` at the approved release using the bank's release procedure, then restart the API and reload Nginx. Keep the prior release available until acceptance is complete.

Verify from an approved internal client:

1. HTTPS certificate, correct internal hostname and login page load.
2. `GET /api/health` returns liveness; `GET /api/health/db` succeeds only from approved monitoring/admin access.
3. Login/logout, permission-denied behavior, and role-specific incident visibility.
4. Dashboard uses existing authorized records; financial amounts remain grouped by currency.
5. Synthetic incident creation, search, detail, associations, export permissions and audit events in a non-production UAT environment before any live use.
6. Nginx, systemd, database, backup and security monitoring alerts operate as expected.

Do not create sample incidents or alter existing records to make a production dashboard look populated. Use the isolated UAT environment for demonstrations.

## 12. Backups, recovery and release rollback

- Schedule encrypted database backups/PITR and record retention and recovery-point objectives approved by the bank.
- Protect backups and the field-encryption/HMAC keys under separate access controls, with documented recovery ownership. A database backup without the matching field-encryption key may not restore readable protected information.
- Rehearse restoration into an isolated recovery database. Verify table counts, incident references, audit history, financial values by currency, and decryption/search of synthetic protected fields.
- Monitor API health, database availability/capacity, backup completion, disk space, failed authentication, privileged access, migrations and exports.
- Keep a copy of the previous application release. An application-only rollback is safe only if it is compatible with the already migrated schema. Migration `0005` has no downgrade path; do not roll back the database by editing Alembic history. If a migration must be reversed, follow the approved backup restore or corrective-forward-migration plan with explicit data-loss analysis.

## 13. Offline-server release checklist

- [ ] All OS packages came from the bank's signed offline repository/package process.
- [ ] Frontend was built with the lockfile on an approved build system; `dist` was checksum-verified after transfer.
- [ ] Python wheels match the target Linux/Python/CPU and were approved/scanned; installation used `--no-index`.
- [ ] Release manifest lists source revision, tool versions, dependency versions, migration heads and checksums.
- [ ] No `.env`, local database, UAT keys, real customer data, `.git`, or `node_modules` is in the release.
- [ ] Runtime and migration DB roles are separate; secrets were injected from the approved store.
- [ ] Target DB identity/revision and verified backup were recorded before migration.
- [ ] TLS, firewall, reverse proxy, monitoring, audit review, access recertification, backup and recovery were accepted by their owners.
- [ ] UAT and production security approval are complete; unresolved blockers below are explicitly accepted or fixed.

## 14. Known production blockers to resolve

This guide does not certify the current application as production-ready. The repository's deployment assessment records unresolved concerns including no built-in MFA/SSO or login throttling, browser bearer-token storage in `sessionStorage`, no database-enforced append-only audit protection, no key-version/rotation workflow, legacy plaintext data concerns, incomplete reference correction/deactivation, and incomplete assignment/approval boundaries. The production frontend bundle also requires a successful build on an approved build host, and end-to-end browser UAT must be completed. Obtain bank security, privacy, architecture, records and operational sign-off before using live banking information.

## 15. Local development is not production

Do not use these development commands on the bank-facing interface:

```bash
uvicorn app.main:app --reload
npm run dev -- --host 0.0.0.0
```

They are not a production process manager or reverse proxy. Keep development/UAT databases, keys, accounts and synthetic records separate from production.
