# EFM-FIR Deployment Readiness

> **Current repository-state clarification (2026-11-17):** Later source includes migration revision 0006 (`0006_type_coded_incident_references.py`) after 0005. The configured database's current revision was intentionally not queried in this Phase 4 increment. Repository migration head and an application's deployed revision are different facts; verify the actual target read-only through the approved change process before any deployment. Do not infer the target revision from the older statements below.

**Status: Not approved for production deployment.** This document describes the existing application and deployment controls still needed. No deployment was performed, and the development server must not be exposed to the bank network.

## Architecture

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, React Router, TanStack Query, Axios, Lucide React, and Recharts. Production output is static files from `frontend/dist`.
- **Backend:** Python 3.11+, FastAPI, Pydantic 2, SQLAlchemy 2, Alembic, psycopg 3, JWT authentication, and Argon2id password hashes.
- **Database:** PostgreSQL. Current source migration graph is linear through `0014` (`0001 -> ... -> 0014`); this describes repository source history, not the revision applied to any deployment database.
- **Application shape:** one API process, one PostgreSQL database, and a separately served frontend. There are no Docker/compose deployment manifests or production reverse-proxy configuration in the repository.
- **Scope:** standalone manual registry and historical retrieval. There is no Clari5 connection, monitoring engine, automated transaction blocking, or scoring engine.

## Current database verification

`alembic heads` reported `0005 (head)`. A read-only `alembic current` against the configured database also returned `0005 (head)`, although the supplied environment context said that database was at 0004. No operation was performed against the configured database beyond this revision read. Verify the intended server, database name, owner, and change record with the database administrator before deployment work; do not infer production state from the local `.env`.

The 0004-to-0005 migration was exercised in an isolated local PostgreSQL database with a synthetic preexisting incident. It preserved the existing incident and tables and created the new structures and indexes. Migration 0005 is forward-only: its downgrade raises an exception. Recovery requires a verified pre-change backup restore into a controlled recovery database or a corrective forward migration. Never attempt to edit applied migrations 0001–0005.

## Backend deployment requirements

- Use a bank-approved, patched Python runtime and isolated virtual environment; pin and scan approved dependency versions before release.
- Serve FastAPI through an approved production ASGI process manager and internal reverse proxy. Do not use `uvicorn --reload` in production.
- Set `APP_ENV=production` so interactive API docs are disabled. Configure strict allowed CORS origins for the deployed frontend only.
- Use least-privilege database credentials. Separate schema migration credentials from the runtime application role where practical; the runtime role should not own the database or be able to alter schema.
- Configure connection limits, timeouts, health checks, process supervision, and a controlled shutdown policy based on bank infrastructure standards.
- Ensure exception responses remain generic and logs do not contain request bodies, credentials, tokens, full account/customer identifiers, or encryption/HMAC material.

## Frontend deployment requirements

- Build with the approved Node.js LTS release using the lockfile (`npm ci`, then `npm run build`).
- Serve `frontend/dist` as static content through an approved internal web tier. Configure SPA fallback to `index.html`, appropriate cache headers, and a restrictive Content Security Policy after validating API requirements.
- Route `/api` only to the approved internal backend address. Do not publish the Vite development server or its proxy to the bank network.
- Configure API origin, TLS, CORS, and browser session policy with the bank web/security teams.

## PostgreSQL and migrations

- Use a supported, bank-approved PostgreSQL release with TLS where connections cross trust boundaries, encrypted storage, least-privilege roles, monitored capacity, and reviewed `pg_hba.conf` rules.
- Preserve backups and test restoration before any production migration. Confirm schema revision and server/database identity before maintenance.
- Deployment migration sequence: take/verify backup; review migration SQL; apply `alembic upgrade head` once through the approved release job; query `alembic current`; verify application health and key record counts; retain logs and approval evidence.
- 0005 adds protected entity/victim fields, entity association review metadata/history, indicator/link tables, and permissions. It was approved as a new forward-only migration. Do not run it automatically during application startup.
- Rollback: there is no supported Alembic downgrade from 0005. If application rollback is required, use the pre-migration backup only under the bank's restore procedure or prepare and review a forward compatibility/fix migration. A database restore may lose writes made after the backup; coordinate and record that decision.
- Keep database backups encrypted, access-controlled, and covered by retention, offsite replication, and restore testing. Include encryption/HMAC key recovery in backup and disaster-recovery planning.

## Environment variables and secret management

Backend settings in `backend/app/core/config.py`:

| Variable | Purpose | Deployment handling |
|---|---|---|
| `DATABASE_URL` | SQLAlchemy PostgreSQL connection | Inject from approved secret/configuration service; never use the developer database |
| `JWT_SECRET` | Signs access tokens | Generate high-entropy value, store/rotate under bank policy |
| `JWT_ALGORITHM` | Token algorithm | Keep to the approved configured algorithm; do not accept algorithm from a token |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access-token lifetime | Set to approved session policy; current default is 30 minutes |
| `FIELD_ENCRYPTION_KEY` | Encrypts new sensitive profile/indicator fields | Stable, high-entropy key in approved KMS/HSM/secret store; plan key versioning, rotation, and recovery before live PII |
| `HMAC_LOOKUP_KEY` | Enables exact-match lookup of protected values | Separate high-entropy secret; preserve securely for lookup continuity and plan rotation |
| `APP_ENV` | Runtime mode | Set `production` to suppress API docs |
| `CORS_ORIGINS` | Allowed browser origins | Exact deployed internal origins only |
| `INCIDENT_ID_PREFIX`, `INCIDENT_ID_SEQ_DIGITS` | Incident ID settings | Replace with the bank-approved ID convention before production |

Do not put production keys in source control, build artifacts, command history, incident records, or a copied developer `.env`. The ignored `backend/.env.uat` created for this local synthetic demo contains UAT-only random keys and must never be promoted or reused for a bank environment. Existing encrypted values require the matching key to decrypt; key loss is a data recovery event.

## Access control and audit

- Permissions are checked by FastAPI dependencies; frontend navigation filtering is not the security boundary.
- Preserve the five existing roles. System Administrator has redacted incident oversight plus user/reference/audit administration, but no incident modification/export or sensitive victim/entity/indicator access by default.
- Review the role matrix against approved job duties before assigning accounts. Use named accounts, strong onboarding/offboarding, periodic access recertification, MFA/SSO integration if available, and approved service-account controls.
- Export endpoints require export permission and emit audit events. Keep exported files within approved protected storage, apply retention controls, and prevent public/static hosting.
- Audit events are application-written, but append-only protection at the database level is not implemented/verified. Audit integrity and privileged DBA access need a bank-approved control before production.

## Backup, recovery, logging, and monitoring

- Establish scheduled encrypted full/incremental backups or PostgreSQL point-in-time recovery, offsite copies, retention, monitoring, and named recovery owners.
- Rehearse restoration into an isolated environment and verify incident counts, currencies, audit records, encrypted-field decryption, and key availability.
- Configure centralized, structured, redacted application and database logs, retention, time synchronization, alert thresholds, and access review. The repository does not configure a production logging/monitoring stack.
- Use `/api/health` for liveness and `/api/health/db` for database readiness. Restrict health endpoint exposure at the reverse proxy as appropriate; do not make operational diagnostics public.
- Monitor API availability, database connections/locks/capacity, migration state, backup success, failed authentication rates, export activity, and encryption failures. Define incident response and escalation.

## Production security gaps / blockers

1. No login throttling, lockout, MFA, or bank SSO integration is implemented.
2. JWT is stored in browser `sessionStorage`; session theft/XSS impact and the preferred cookie/SSO model require security review.
3. Encryption/HMAC implementation has no key version/rotation workflow. Legacy plaintext columns/data are not migrated or scrubbed, so do not assume all historical data is encrypted.
4. Audit data has no database-enforced append-only control or tamper-evident chain.
5. No production reverse-proxy, CSP, deployment manifests, centralized logging, monitoring, backup/restore automation, or disaster-recovery runbook is configured here.
6. The latest previously completed backend verification recorded 70 passing tests on a newly created isolated PostgreSQL database. Focused tests added in the current work increment have not run because the isolated PostgreSQL endpoint is unreachable. TypeScript checking passed. The latest `npm run build` attempt reached Vite but esbuild could not start (`spawn EPERM`); a production build is therefore not currently verified.
7. No automated browser walkthrough is configured. Complete and record the scenarios in `UAT_TEST_PLAN.md` using approved, non-production accounts and data.
8. Reference administration supports fraud categories/types, detection channels, and branch creation. Statuses and severity are fixed by application rules; category/type/branch maintenance is create-only, with no edit/deactivate workflow. Confirm the operational data-maintenance process before go-live.
9. Historical XLSX/CSV import is implemented with preview, validation, duplicate-ID checks, and authenticated importer attribution. Validate it against the bank-approved workbook and legacy-data rules before production. CSV exports cover incidents and grouped incident reports; entity, victim, and indicator history reports are not implemented.
10. Complete bank security, privacy, architecture, records-retention, data residency, backup/recovery, and operational approval before handling live banking data.

## Functional and role-flow gaps

These are business-control decisions and implementation gaps that should be resolved before production:

1. **Incident assignment is incomplete.** The incident table has an `assigned_officer_id`, and details can display an assignee, but there is no assignment API or user interface. Review queues are not scoped to assigned officers, and there is no workload ownership workflow.
2. **Reviewer scope is broad.** EFM Manager and EFM Supervisor share `incident.review`. Both can move incidents through review transitions, close them, reject them, and confirm or reverse incident fraud classification. There is no separate approval permission or manager-only final approval gate.
3. **Incident edit boundaries are broad.** EFM Officer and EFM Supervisor have `incident.edit`; the update service currently has no owner/assignment check and no status restriction. A permitted editor can update another user's incident, including one already closed or rejected.
4. **Reference data lifecycle is partial.** Approved values can be added, but existing category/type/branch entries cannot be corrected or deactivated through the UI. Statuses are fixed; channels are maintained as a configured list. Confirm reference-data ownership and correction controls.
5. **Historical intelligence reporting is incomplete.** Incident and grouped incident CSV reports are implemented. Entity/indicator association history and victim-history reports are not included.
6. **Historical import needs business acceptance.** The importer preserves source Incident IDs and original registrar text, while recording the authenticated importing user separately. Confirm duplicate, missing-field, status-mapping, and old-currency rules with the records owner before a live import.

The latest role-flow fix prevents reviewers from submitting another user's draft. Submission is restricted to the registering user. It did not add assignment or approval permissions.

## Controlled local UAT commands (PowerShell)

Run the commands from an approved local UAT workstation only. `UAT_DATABASE_URL` must point to the already seeded local database and must not be the configured operational database. Load the ignored UAT-only keys from `backend/.env.uat` without displaying them:

```powershell
Set-Location "D:\Wegagen Material\project\EFM-FIR\backend"
$env:UAT_DATABASE_URL = & .venv\Scripts\python.exe -c "from app.core.config import get_settings; from sqlalchemy.engine import make_url; print(make_url(get_settings().database_url).set(database='efm_fir_uat_63ad95d3').render_as_string(hide_password=False))"
Get-Content .env.uat | Where-Object { $_ -match '^(FIELD_ENCRYPTION_KEY|HMAC_LOOKUP_KEY)=' } | ForEach-Object {
    $parts = $_.Split('=', 2)
    Set-Item -Path ("Env:" + $parts[0]) -Value $parts[1]
}
$env:DATABASE_URL = $env:UAT_DATABASE_URL
alembic current
Remove-Item Env:DATABASE_URL
python -m scripts.seed_uat_data
$env:DATABASE_URL = $env:UAT_DATABASE_URL
python -m scripts.create_admin --username uat-admin --full-name "UAT Administrator"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second PowerShell window, build/serve locally (do not bind to a bank-facing interface):

```powershell
Set-Location "D:\Wegagen Material\project\EFM-FIR\frontend"
npm ci
npm run build
npm run dev -- --host 127.0.0.1
```

For bank deployment, replace these local commands with the reviewed internal release pipeline, approved reverse proxy, secret injection, and monitoring procedures. No deployment is authorized by this document.

## Phase 4 functional status clarification

- Incident, victim, people/organization, indicator, and cross-incident history CSV endpoints are present in source, subject to role permissions and redaction. The reports page applies shared filters and now presents a UTC generated-at value from the export response. Database-backed endpoint tests and file inspection were not performed in this phase.
- Historical Intelligence is a dedicated discovery page. Exact-match restrictions for protected indicators and existing permission gates remain. Its usability, relevance, and role-specific results require named-account browser UAT.
- The dashboard contains database-backed filtered summaries, currency-separated financial measures and trend/grouping sections; a dashboard action links to the shared-record history report. Production reconciliation against approved data is pending.
- Reference CRUD is available for selected existing reference types, but workflow statuses and severity remain controlled. Confirm the permitted values and code ownership with EFM management before deployment.
- The automated backend baseline previously reported 70 passing tests; this is historical evidence, not a current Phase 4 test result. Python compilation, TypeScript check, and production build passed in Phase 4; no database was accessed. Current unverified scenarios are recorded in `PHASE_STATUS.md`, `UAT_TEST_PLAN.md`, and `IMPLEMENTATION_CHECKLIST.md`.

Older paragraphs in this document describe earlier project snapshots. Where they conflict with this dated clarification or the current source, verify the exact deployed revision and repeat checks under change control; do not treat historical test counts or migration reads as current deployment evidence.

## Phase 5 business acceptance status

- Historical Intelligence clears stale results when criteria are edited and resets its page position. Python compilation, TypeScript check, and production build passed; browser behavior has not yet been exercised by a UAT user.
- UAT scenarios are prepared, but no named-role business walkthrough or database-backed test was performed in this phase. No application database was accessed.
- Five business decisions remain open and are listed with recommended options in `BUSINESS_DECISIONS_FOR_ACCEPTANCE.md`. Production use remains blocked on those decisions where applicable, successful role-based UAT, database test evidence, and the security/operations approvals above.
- The source-only module usability findings and recommended follow-up are recorded in `PHASE_5_BUSINESS_REVIEW.md`; they do not substitute for officer/supervisor/manager acceptance.
- Phase 5.2 Python compilation, TypeScript checking, and production build passed. Backend pytest was not run because `TEST_DATABASE_URL` is unset; no database was accessed. The frontend has no test runner, and named-role/browser UAT is still required.
- Phase 5.3 returned the registrar's stable user ID in incident responses and uses it for draft-submit action visibility; the backend ownership check remains authoritative. Compilation, TypeScript, and production build passed. Dashboard/report values were reviewed in query source only; no database reconciliation or export execution was performed.
- Dashboard registered/status counts now link to Incident Registry with active dashboard filters carried over. Compilation, TypeScript, and production build passed; interactive links and count-to-record reconciliation remain untested in browser/UAT.
## Increment 15 source status (not a release approval)

Current source behavior and checks are summarized in `INCREMENT_15_IMPLEMENTATION_STATUS.md`. No migration was added or applied for Increment 15. The repository's source migration head remains `0014`, but PostgreSQL state was not inspected. No target environment, database, backup, release, or rollback was verified in this increment; this update does not authorize deployment.

## Increment 16 status

Department ownership summaries and selector contract changes are source-level changes only. The source migration head remains 0014 and no migration was added or applied. Database connection, PostgreSQL schema validation, browser UAT, named-role acceptance, production scanner configuration, backup/restore rehearsal, and operational sign-off remain outstanding. Offline SQL rendering succeeded from 0007 through 0014; rendering the complete chain is blocked by historical inspector-dependent revisions. This is not UAT or production readiness approval.

### Evidence and audit source boundary

The current source uses an explicitly configured absolute scanner executable; an empty, missing, invalid, or non-executable configuration does not enable downloads, and objects remain quarantined until a clean scan. The target deployment scanner path, service-account permissions, and operational scan behavior were not inspected in this increment. The application audit API exposes listing only, but database-level update/delete protection and audit tamper evidence were not verified; the database owner and security reviewer must verify those controls before UAT sign-off.
