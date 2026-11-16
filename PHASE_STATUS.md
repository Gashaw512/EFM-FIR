# EFM-FIR Phase Status

Snapshot after incident registry, reporting, reference administration, and initial historical intelligence implementation.

## Completed

### Foundation and authentication
- FastAPI backend, SQLAlchemy 2.0, PostgreSQL, Alembic, React + TypeScript + Vite
- Environment-based configuration, health endpoints (`/api/health`, `/api/health/db`)
- React + TypeScript + Vite + Tailwind frontend with the corporate color palette
- Reference data seeding: eight fraud types, nine incident sources, eight statuses, five roles

- Username/password login, Argon2id hashing, JWT with expiry, server-side logout (token revocation), `/auth/me`
- Inactive accounts cannot authenticate; existing tokens of deactivated users stop working
- Role-based access control enforced by FastAPI dependencies; permissions stored in PostgreSQL
- User management (list, search, filter by role/status, create, edit, activate/deactivate, assign roles, administrative password reset) with safeguards against self-lockout and removing the last administrator
- Audit entries for login, logout, failed login, and user administration (no secrets recorded)
- Secure first-administrator bootstrap script (no hard-coded credentials)
- Application shell: collapsible and responsive sidebar, permission-filtered navigation, breadcrumbs, user information, logout, loading/error/empty/unauthorized states
- Incident registration, registry, details, review/status/confirmation flows, financial validation and audit history
- Dashboard and CSV reports backed by PostgreSQL; financial totals grouped by currency
- Reference data and audit trail pages
- Entity, victim, and historical indicator APIs/pages added; encryption/HMAC support is implemented for new sensitive values
- Migrations 0002–0005 extend the initial schema; prior migrations remain unchanged

## Outstanding

### Remaining before controlled UAT
- Complete interactive browser walkthrough and sign-off from named UAT roles; browser automation is not configured.
- Complete reference-data management for approved channels/statuses and confirm approved bank values; no operational values should be fabricated.
- Review legacy plaintext fields, encryption key rotation, audit integrity, rate limiting, session storage, and deployment controls with bank security/governance.
- Complete bank approval for operations, monitoring, backups, disaster recovery, and secret/key management.

## Independent verification snapshot (2026-11-07)

- Read-only `alembic heads` and `alembic current` both reported `0005 (head)` for the configured database; no upgrade or data mutation was run against it.
- Full backend suite rerun against a newly created, loopback-only isolated PostgreSQL database: **62 passed** (one Starlette/httpx deprecation warning).
- Frontend `npm run build`: **passed** after rerunning outside the sandbox because the sandbox denied esbuild child process creation (`spawn EPERM`). Route inventory was inspected; no browser automation is configured, so interactive browser walkthrough remains unverified.
- The owner-supplied logo file is absent from `frontend/public/assets/branding/`; the application shows the neutral placeholder. No logo artwork was invented or downloaded.
- Frontend brand tokens now use orange `#FF6600`, deep blue `#00334E`, slate `#64748B`, and white `#FFFFFF`; semantic status colors remain available for meaning and validation.
- Dashboard branch distribution was added using the existing `branches` table and filter conditions. This is a query/API/UI addition only; no migration was created.
- A successful production build and backend suite do not establish production readiness; security, governance and deployment approvals listed above remain outstanding.

## Known issues and decisions pending
1. Alembic head and the configured database both report 0005. The configured database was inspected read-only; no migration or test data was written to it.
2. Migration 0004 -> 0005 passed on an isolated local PostgreSQL database, preserving a synthetic preexisting incident and existing tables.
3. The full backend suite passed (62 tests) on a separate isolated PostgreSQL database. Frontend production build passed.
4. A synthetic UAT dataset (8 incidents, 3 entities, 3 victims, 3 indicators) was created and the seed script's repeat run made no changes. Interactive browser review remains.
5. Existing legacy plaintext columns/data are not automatically migrated or scrubbed; encryption covers new records written through the new services.
6. Encryption key rotation/recovery, database-enforced append-only auditing, and login rate limiting are not implemented/verified.
7. The access token remains in `sessionStorage`; assess bank SSO or hardened cookie-based sessions before production.
8. No frontend automated test suite is configured. Production bundle splitting is active.
9. The application requires bank IT security, architecture, data protection, and governance review before production. Use synthetic data only.
