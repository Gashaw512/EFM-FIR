# EFM-FIR Technical Assessment

> **Status:** This is a historical baseline assessment, not a description of the current feature set. Since that snapshot, incident, entity, victim, indicator, reporting and import modules have been implemented. Use [PHASE_STATUS.md](PHASE_STATUS.md), [UAT_TEST_PLAN.md](UAT_TEST_PLAN.md), and [IMPLEMENTATION_CHECKLIST.md](IMPLEMENTATION_CHECKLIST.md) for current source-aligned status and verification. The latest prior full backend run recorded 70 passes; tests added in the current victim-in-incident increment remain unexecuted because the isolated test PostgreSQL endpoint is unavailable. Production build and browser UAT are not verified.

**Assessment date:** 6 November 2026  
**Scope:** Repository inspection of the checked-out baseline (`0c66b39`, “Initial EFM-FIR Phase 2 baseline”). No files containing environment secrets were read. No application tests, migrations, or builds were run as part of this assessment. This is a code review snapshot, not a penetration test or production security approval.

## Executive summary

The repository is a functioning Phase 1/2 foundation, not a complete fraud registry. The current stack matches the required architecture. Backend-enforced permission checks, Argon2id password hashes, signed short-lived JWTs with server-side revocation, a bootstrap administrator flow, a user management API/UI, reference reads, a database-backed dashboard, and a synthetic PostgreSQL test suite are present.

The SQLAlchemy models contain much of the planned Phase 3/4/5 table scaffolding, but there are no incident/entity/victim CRUD/search APIs, no incident workflow service, and no usable pages for those modules. Encryption and HMAC key settings exist, and `cryptography` is installed, but no encryption/HMAC implementation or use was found. The system is therefore unsuitable for real customer or incident data until data-protection controls and operational review are completed.

Most urgent correctness issue: dashboard financial totals sum amounts without grouping by currency, and its response exposes those totals as unqualified numbers. The UI says conversion is not applied, but this does not prevent an invalid cross-currency total. Also, the System Administrator has no `incident.view` permission, so cannot see the dashboard or incident data. This conflicts with the required administrator oversight visibility and should be corrected through an explicit permission decision and tests.

## Repository inventory and actual functionality

### Backend

- `backend/app/main.py`: FastAPI application, CORS configuration, router registration, and production-only OpenAPI-doc disabling.
- `backend/app/core/config.py`: environment-backed settings for database URL, JWT, encryption/HMAC keys, incident ID format, and CORS. The database URL is required; encryption/HMAC settings default to empty strings and are not currently validated at startup.
- `backend/app/core/security.py`: Argon2id hashing and verification, password-strength check, HS256/384/512 JWT issuance/validation, issuer/expiry/required-claim checks, random `jti`.
- `backend/app/api` and `backend/app/services`: health checks; authentication, logout/revocation, `/me`; user listing/creation/update/role listing; fraud-type/status reads; dashboard aggregates/charts/recent incidents. Permissions are checked using `require_permission` at route boundaries.
- `backend/app/models`: access and reference data plus incident, financial impact, status history, relationship, note, evidence metadata, audit, entity/identifier, and victim schemas.
- `backend/scripts`: idempotent seed script and a password-prompt/environment-fed first-admin bootstrap script.
- Migrations `0001` and `0002` are present; PostgreSQL is used directly, including UUID, JSONB, and PostgreSQL-specific queries.

### Frontend

- React 18, TypeScript strict mode, Vite, Tailwind, React Query, Axios, React Hook Form/Zod, Recharts, and Lucide React are configured.
- Implemented pages: login, dashboard, administrator user management, system status, unauthorized, and generic placeholder.
- The navigation lists incident registry, entity intelligence, victim registry, historical search, related incidents, reports, Excel management, audit trail, and administration. Routes other than dashboard/admin/status are placeholders; no matching backend modules exist for those product features.
- Corporate colors are configured in `frontend/tailwind.config.js`. UI includes shared table/form state components and responsive navigation.

### Tests and tooling

- Six backend test modules cover auth, bootstrap, dashboard, health, RBAC, and user management. Tests use synthetic records and a real PostgreSQL test database, run migrations, seed reference data, and clear tables after tests.
- `backend/tests/conftest.py` defaults `TEST_DATABASE_URL` to `postgresql+psycopg://postgres@localhost:54329/efm_fir_test` and drops/recreates that database's `public` schema. This is destructive to the configured target; explicit target verification and an isolated disposable database are essential before any test run.
- No frontend test runner or frontend tests are present. `npm run build` runs TypeScript build mode and Vite bundling.
- Test/build execution and database connectivity were not verified during this read-only assessment.

## Findings

### Critical correctness and privacy risks before real data

1. **Cross-currency dashboard aggregation.** `backend/app/services/dashboard.py` sums `total_exposure`, `actual_loss`, and `recovered_amount` across all matching financial rows with no currency grouping. `DashboardSummary` uses unqualified numeric fields. `frontend/src/pages/Dashboard.tsx` formats them as plain numbers. This creates misleading financial totals. Return values grouped by currency and use `Decimal`/JSON decimal-safe representations; do not aggregate currencies together.
2. **Sensitive-field protection is schema-only.** `FIELD_ENCRYPTION_KEY` and `HMAC_LOOKUP_KEY` are configured, and identifier/victim columns are `LargeBinary`/HMAC fields, but no code encrypts/decrypts or computes HMACs. Entity names, aliases, addresses, free-text notes, account-related references, victim supporting references, and audit JSON remain plaintext fields. No sensitive-field access permission or field-level response policy exists yet.
3. **Administrator oversight access mismatch.** `ROLE_PERMISSIONS` gives System Administrator only `user.manage`, `reference.manage`, and `audit.view`; it lacks incident/dashboard view. `README.md` explicitly confirms administrators land on Administration. This conflicts with the product requirement for authorized dashboard and incident visibility. Add narrowly scoped oversight visibility and route/record-level tests; do not infer permission to create, edit, export, or access all sensitive identifiers.
4. **Audit history is not yet comprehensive or immutable.** `record_audit` is used for authentication and user administration; incident/entity operations do not exist. `audit_logs.previous_value/new_value` are unrestricted JSONB, so future code could persist sensitive values unless serializers are explicitly redacted. Append-only enforcement is only a model comment/roadmap item; no database privilege or trigger enforces it.

### Authentication, authorization, and operational security

- Backend route dependencies enforce current permissions, and current tests exercise the present route matrix. This is a good foundation. Permissions are computed on each request from current database role links; inactive users are rejected and revoked tokens checked server-side.
- There is no login throttling, rate limiting, lockout, or credential-stuffing control. This is acknowledged in `README.md`; production needs a bank-approved gateway/control or application implementation with audit-safe behavior.
- JWT bearer tokens live in browser `sessionStorage` (`frontend/src/lib/api.ts`), which is exposed to successful same-origin script injection. No CSP configuration is visible. Consider an approved SSO flow or httpOnly Secure SameSite cookie with CSRF protection before deployment.
- Administrative password reset changes the hash but does not revoke the affected user's existing JWTs. Existing tokens remain usable until expiry unless the user is disabled. Add a credential/session version or revoke that user's active tokens on reset.
- Startup does not validate JWT secret length or encryption/HMAC key presence; JWT validation fails only when token creation/decode invokes `_secret()`. Empty encryption/HMAC secrets are currently accepted because no crypto service uses them.
- `APP_ENV` is a free-form string, and docs are hidden only for exact `production`; environment validation and deployment configuration should fail closed for production-like values. CORS allows credentials and is controlled by configured origins; production allowlist must be explicit.
- Health DB endpoint is unauthenticated and intentionally returns only generic connectivity status. SQL exceptions are converted to generic 503. No global structured error handling or sensitive-safe application logging policy is implemented.
- User administration audit does not store submitted passwords, and login errors are generic. `UserUpdate.email` cannot clear an existing email because `None` means “not provided” and empty input normalizes to `None`; API patch semantics need an explicit unset/null distinction.

### Database design, constraints, and migrations

- `0001_initial_schema.py` constructs the initial schema from the current live `Base.metadata`. This makes a historical migration non-deterministic: future model changes could change the schema created by replaying `0001`. Replace the pattern only through a carefully planned new-baseline strategy; never rewrite an already applied migration. Document existing installation compatibility and test fresh and upgrade paths.
- `0001` downgrade calls `Base.metadata.drop_all`, which drops the schema objects known to the current models. Do not use downgrade as an operational rollback on a database with data.
- Many primary and commonly filtered columns have indexes, but index coverage should be revisited against actual incident/entity search/list access patterns. Examples currently lacking explicit index coverage include several incident foreign keys (`fraud_subtype_id`, `source_id`, `registered_by_id`, `last_updated_by_id`), `entity_identifiers.identifier_type`, and incident victim financial link access patterns. Add only indexes supported by query plans/workloads in new migrations.
- FinancialImpact has nonnegative checks and permits recovery above loss only with an adjustment note. It does not constrain successful amount vs exposure, or define cross-field business semantics; `IncidentVictim` amounts lack nonnegative checks, currency, and exact `Decimal` annotations (the DB uses `Numeric`, Python model typing is `float`). Constraints and tests should encode approved rules.
- Incident dates have no chronology constraints. Status history table exists but there is no enforced transition state machine or guaranteed history write. Related-incident uniqueness is directional, so reverse duplicates are possible. Entity association status and entity type are free-form strings without database checks/reference relations.
- Entity/identifier schema has no source, evidence reference, confidence, verification/review history, reviewer, or review timestamps. Association status alone does not satisfy the requirement to preserve provenance and review decisions. There is no victim status/history model.
- `Incident.is_confirmed_fraud` is a boolean directly on incident, while entity status is separately free-form. Its meaning and authorized transition need an explicit business definition. Presence in an incident must never imply a confirmed entity.
- Branch and some reference models exist without complete administration APIs, official values, or bank-supplied source/template mappings. Seed data contains the label `Clari5 Identified`; this is not an integration, but it conflicts with the standalone terminology and should be reviewed as a reference-data decision.

### API and frontend gaps

- No incident registration/list/detail/edit/search/status-transition/relationship/financial API exists. Current reference API serves only fraud types and statuses; source/subtype/branch data are not exposed for incident forms.
- No entity/victim registry or historical indicator search API exists. No encryption-aware sensitive-field authorization exists.
- No export/import, report, audit-view, evidence storage/download, or investigation-note API exists. Evidence model stores metadata only, not files; no bank-approved private storage integration or download authorization is present.
- Frontend module pages are placeholders, no frontend tests exist, no API schema generation/contract check is configured, and no visible pagination/filter workflows exist outside users/dashboard.
- Dashboard performs multiple aggregate queries without cache/materialized summaries. This is acceptable for the current early-stage footprint, but query plans and indexes should be evaluated when volume and real workloads are known.
- Current dashboard KPI set is described as nine metrics, but needs currency grouping. `confirmed_incidents` terminology also needs a definition and UI explanation.

### Deployment readiness

- Repository documentation explicitly limits use to synthetic data and requires bank IT security, architecture, data protection, and governance approval. No production deployment manifests, reverse proxy/TLS configuration, secrets manager integration, backup/recovery runbook, monitoring/alerting, SSO, or operational rotation procedures were found.
- `.env` is ignored by Git and `backend/.env` exists locally; its contents were not opened. `frontend/node_modules` exists locally. No working tree changes were present during inspection.
- Python dependency requirements are version-ranged without a Python dependency lockfile. Frontend has a committed npm lockfile. Production dependency vulnerability review and reproducible Python installs remain outstanding.

## Existing strengths

- Required technology stack and corporate color palette are already in place.
- Passwords are Argon2id hashes, bootstrap passwords are not hard-coded, unknown-user login work uses a dummy hash, and user-facing invalid credentials are generic.
- JWT algorithm is allow-listed, issuer and required claims are checked, tokens have a unique identifier and expiry, logout revocation is checked per request, and inactive accounts stop working.
- Explicit backend RBAC dependencies, self-lockout/last-admin safeguards, password omission from user responses, and audit events for auth/user administration are implemented.
- ORM statements use SQLAlchemy expressions rather than interpolating user values into SQL; health query is a fixed literal query.
- Tests are isolated by a PostgreSQL URL, use synthetic data, and exercise authorization, auth, user workflows, dashboard, and health. Their destructive schema behavior must remain prominently controlled.

## Priority recommendations

1. Resolve role oversight access, dashboard currency grouping/precision, and the definition of confirmed fraud before treating the dashboard as authoritative.
2. Design the incident workflow and permissions before implementing CRUD; add backend schemas/services/routes, status history, validated financial records, and a polished registry UI in Phase 3.
3. Implement key management and authenticated encryption/HMAC with rotation/versioning, source/evidence/confidence and entity review history, sensitive-field permissions, and redacted audit policy before loading sensitive personal data.
4. Add safe session revocation on password reset, login abuse controls, production startup configuration validation, and deployment security controls.
5. Add API/UI coverage for entities, victims, relationships, indicator searches, notes, evidence references, reports/import/export, and audit governance in controlled later phases.
6. Add frontend tests and API contract checks; run backend tests only after independently verifying the configured disposable PostgreSQL test target. Build/test evidence should be recorded per change.

## Areas not verified

No tests, frontend build, migration upgrade, database inspection, dependency scan, threat model workshop, external integration, or deployment was performed. The claims in existing status documents (including 43 passing backend tests and a prior frontend bundle size) are repository documentation, not results independently reproduced in this assessment.
