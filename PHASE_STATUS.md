# EFM-FIR Phase Status

Snapshot at the end of Phase 2.

## Completed

### Phase 1: Foundation
- FastAPI backend, SQLAlchemy 2.0 models for all planned tables, Alembic migration 0001
- Environment-based configuration, health endpoints (`/api/health`, `/api/health/db`)
- React + TypeScript + Vite + Tailwind frontend with the corporate color palette
- Reference data seeding: eight fraud types, nine incident sources, eight statuses, five roles

### Phase 2: Authentication, access control, layout, dashboard
- Username/password login, Argon2id hashing, JWT with expiry, server-side logout (token revocation), `/auth/me`
- Inactive accounts cannot authenticate; existing tokens of deactivated users stop working
- Role-based access control enforced by FastAPI dependencies; permissions stored in PostgreSQL
- User management (list, search, filter by role/status, create, edit, activate/deactivate, assign roles, administrative password reset) with safeguards against self-lockout and removing the last administrator
- Audit entries for login, logout, failed login, and user administration (no secrets recorded)
- Secure first-administrator bootstrap script (no hard-coded credentials)
- Application shell: collapsible and responsive sidebar, permission-filtered navigation, breadcrumbs, user information, logout, loading/error/empty/unauthorized states
- Dashboard from live PostgreSQL queries: nine KPIs, four charts (monthly, fraud type, status, source), filters (dates, fraud type, status), paginated recent-incidents table
- 43 automated backend tests, run against a real PostgreSQL 16 database (migrations built from empty)
- Migration 0002 (revoked tokens, last login, confirmed-fraud flag)

## Outstanding

### Phase 3: Incident registry (not started)
Incident registration form, backend-generated configurable Incident ID, listing/search/filter, detail and edit pages, status history and transitions, financial validation, fraud type administration dropdowns.

### Phase 4: Historical intelligence (not started)
Entities and identifiers, victims, entity-to-incident and victim-to-incident links, field encryption and keyed HMAC indexes, historical indicator search, related incidents.

### Phase 5: Reporting and administration (not started)
Reports and exports (Excel/PDF), Excel import/export mapped to the bank's official template, audit trail viewer, append-only audit enforcement at database level, administration of reference data (fraud types, subtypes, statuses, sources, branches, departments, currencies, Incident ID format), investigation notes and evidence storage.

### Phase 6: Testing and deployment preparation (not started)
Frontend tests, security review, backup/recovery procedures, bank internal deployment preparation.

## Known issues and decisions pending
1. System Administrator has no incident or dashboard access under the current role matrix; confirm this is intended.
2. Dashboard totals add amounts across currencies; multi-currency handling must be decided before Phase 3.
3. "Confirmed fraud" is a boolean flag on incidents (no "Confirmed" status exists); confirm the definition.
4. No login rate limiting or account lockout.
5. The access token is kept in `sessionStorage`; an httpOnly cookie with CSRF protection or bank SSO is recommended before production.
6. No frontend automated tests yet; production bundle is about 787 kB (code-splitting deferred).
7. Migration 0001 builds tables from current model metadata. Future schema changes must be new migration files; do not edit applied ones.
8. The application is not production-ready and requires review by the bank's IT security, architecture, data protection, and governance functions. Use synthetic data only.
