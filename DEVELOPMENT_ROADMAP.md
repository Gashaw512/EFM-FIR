# EFM-FIR Development Roadmap

This roadmap keeps the current FastAPI/PostgreSQL and React/TypeScript architecture. Work is sequenced around safe data handling and explicit banking decisions. No phase authorizes production use of real customer records by itself.

> **Current status:** The Phase 3–5 incident, entity, victim, indicator, import, dashboard and reporting code is substantially implemented; the original phase descriptions below are planning history and should not be read as a claim that these modules are absent. Current gaps and verification evidence are tracked in [PHASE_STATUS.md](PHASE_STATUS.md), [UAT_TEST_PLAN.md](UAT_TEST_PLAN.md), and [IMPLEMENTATION_CHECKLIST.md](IMPLEMENTATION_CHECKLIST.md). Production readiness remains unverified.

> **Coordination update (30 November 2026):** Persistent incident-linked requests, department membership scoping, response review, secure request/response attachment links, scoped dashboard/report metrics, and request last-activity display are present in source through migration `0014`. The revised routing workflow distinguishes mapped normal recipients from reasoned exceptions using existing assignment authority. These changes have database-independent test coverage; database migration execution and browser/UAT acceptance remain unverified. No policy approval is implied.

## Phase 1 — Foundation (repository status: implemented; verify as needed)

- FastAPI, SQLAlchemy 2, PostgreSQL, Alembic, Pydantic, React, TypeScript, Vite, Tailwind, core settings, health checks, and reference models exist.
- Keep migration history immutable. Before future schema work, document compatibility of the metadata-driven `0001` baseline and verify new upgrade paths on disposable databases.

## Phase 2 — Authentication, RBAC, user management, dashboard (implemented with open corrections)

- Existing: Argon2id login, JWT expiry/revocation, `/me`, backend permission checks, five roles, admin bootstrap, user management, basic dashboard and reference reads.
- Resolve administrator oversight permission explicitly and add tests that cover dashboard/incident visibility without granting create/edit/export or sensitive-field permissions by implication.
- Change dashboard financial responses to totals grouped by original currency and use decimal-safe serialization; add mixed-currency regression cases.
- Define confirmed-fraud semantics and ensure a reported incident cannot automatically mark an entity confirmed.
- Invalidate a user's active sessions after password reset; agree and implement login abuse throttling.
- Validate production settings at startup. Plan approved SSO or hardened session storage before deployment.
- Correct email patch semantics and update any stale phase descriptions in the status UI/docs.

## Phase 3 — Complete Fraud Incident Registry

### Design inputs

- Confirm required incident fields, official incident ID format, fraud type/subtype/source/status values, branch/department/currency references, date semantics, workflow roles, mandatory fields, and allowed status transitions with EFM and governance owners.
- Approve financial rules for attempted amount, successful amount, exposure, actual loss, recovery, correction/adjustment notes, and any per-victim allocation. Preserve currencies as recorded; no implicit conversion.

### Deliverables

- Backend incident create/list/search/detail/update endpoints with explicit permission dependencies and server-generated incident references.
- Service-level workflow and transition validation with mandatory status history and complete change audit; define edit/review separation of duties.
- Exact decimal schemas, database checks/indexes in new Alembic migrations, pagination/filter bounds, and synthetic API tests.
- Responsive incident list, registration form, detail/edit page, status history, clear currency-specific financial displays, and backend-driven reference dropdowns.
- Verify migration upgrade against a disposable copy/fresh test database, backend tests, frontend tests when added, and production frontend build.

## Phase 4 — Entity Intelligence and Victim Registry

### Security and policy gates

- Approve data classification, permitted personal fields, purpose and retention, source/evidence requirements, confidence vocabulary, under-review/confirmed/rejected states, who may see/reveal identifiers, and key custody/rotation/recovery procedures.
- Do not ingest real identities until cryptography, key management, authorization, audit redaction, and operational controls have passed bank review.

### Deliverables

- Versioned authenticated encryption and keyed-HMAC lookup services, normalization rules, key rotation plan, failure-safe behavior, and synthetic cryptographic tests.
- Entity/victim models and migrations with provenance, evidence/source, confidence, review state/history, reviewer, timestamps, and explicit links to incidents.
- Permissions for masked data, sensitive reveal, search, and review; backend applies them to each response and query.
- Historical exact indicator search for account/telephone/device/transaction references with safe result disclosure and access audit.
- UI for entities, victims, related incidents, evidence references, and review history; never infer guilt from an incident link.

## Phase 5 — Reports, Excel management, audit governance

- Confirm approved reports, access scopes, official Excel template, supported columns, validation/error workflow, volume limits, and retention before implementation.
- Implement currency-separated reports, authorization on every export/download, safe spreadsheet formula handling, strict file size/type validation, and synthetic import/export tests.
- Add audit viewer with sensitive value redaction, append-only enforcement at the database privilege/trigger layer, retention/archival policy, and review workflow.
- Add reference administration with audit trail, effective use safeguards, and change permissions. Keep seed/reference changes idempotent and migration-safe.
- Add bank-approved private evidence storage with integrity checks, download authorization, malware scanning if required, and retention controls; metadata-only storage is not evidence-file support.

## Phase 6 — Security hardening, testing, deployment preparation

- Complete a bank-led threat model, privacy/data protection review, application security testing, dependency review, and least-privilege DB/service account review.
- Add login abuse prevention, approved SSO/session strategy, CSP/security headers, TLS/reverse proxy settings, secrets management, key rotation, safe logging, health/metrics policy, alerting, and database backup/restore procedures.
- Add frontend unit/component and end-to-end tests plus API contract checks. Use synthetic records and an independently verified disposable PostgreSQL database only.
- Exercise fresh install and forward migration from supported prior revisions. Never use production data in automated tests; never use destructive migration downgrade as rollback.
- Produce deployment/runbook documentation, operational ownership, incident response and audit review process, recovery objectives, and formal sign-offs before go-live.

## Delivery gates for every feature

1. Inspect affected models, routes/services, permissions, frontend, migrations, and current tests.
2. State intended scope and business assumptions; obtain domain approval where a policy choice changes data meaning or access.
3. Implement with a new migration where needed and preserve existing data.
4. Add synthetic regression tests and frontend tests for changed behavior.
5. Verify test database target before any suite that rebuilds schemas; run backend tests, frontend tests, and frontend build as applicable.
6. Report actual commands/results, migration implications, unresolved decisions, and remaining risks. Do not claim unrun checks passed.

## Increment 15 source status

The latest source and verification status is recorded in [Increment 15 implementation status](INCREMENT_15_IMPLEMENTATION_STATUS.md). It supersedes older source statements that request creation requires an ownership mapping. Fraud Type ownership is routing guidance; when no effective mapping exists, the requester selects an active department. Routing outside a configured or conflicting mapping remains separately controlled. This does not approve new permission policy or automatic escalation.

## Increment 16 verification note

The Department User selector contract now returns the active flag required by the client. Department administration exposes current primary/supporting Fraud Types and links to the same ownership editor/history used in the Fraud Incident Types section. The database model and migrations are unchanged. Source, unit tests, Python compilation, and frontend production build were verified; no PostgreSQL, browser, UAT, or deployment verification occurred. Full-chain offline SQL rendering remains limited by schema inspection in legacy revisions 0002 and earlier.

## Operational Intelligence / Email Delivery source note (2026-12-01)

The current source adds permission-checked deterministic operational questions through existing dashboard and coordination services, plus System Administrator configuration and explicit tests for an outbound TLS SMTP transport. It adds no new database, schema, roles, automatic notification policy, external model, or dependency. The implementation has focused database-independent tests; actual operational database access, browser role journey, mail-server connectivity, Microsoft 365 authentication approval, and production readiness remain unverified. See [Phase Status](PHASE_STATUS.md) and [Email Delivery Configuration](docs/EMAIL_DELIVERY_CONFIGURATION.md).

The Notifications and AI Intelligence administration views are separated. Email settings support explicit administrator testing. Notification Engine Module 1 now provides the persistent outbox and bounded delivery/retry foundation; business event hooks, approved recipient policy, and editable templates remain future work.

The EFM Intelligence administration experience is now a permission-gated section within the existing EFM Intelligence page, rather than a second navigation entry. It reuses operational source/capability controls and reports the absent knowledge indexing, operational model configuration, and training functionality honestly. Source connection health is the last recorded connection test, not a continuous health probe. No knowledge workflow or production AI capability is implied; see the latest entry in `PHASE_STATUS.md`.

Notification Engine Module 1 adds a forward-only persistent outbox and an opt-in worker foundation; workflow event hooks and approved recipient policies remain future work. See [Notification Engine](docs/NOTIFICATION_ENGINE.md). Do not enable the worker until migration `0016` and approved mail transport are verified.
