# EFM-FIR Implementation Checklist

This checklist tracks source-verified improvements for the existing incident-centered historical registry. It does not approve business-policy changes or production use.

## Baseline and evidence

- [x] Inventory FastAPI routes, services, schemas, permissions, models, frontend pages/routes, tests, migrations, and project documentation.
- [x] Compare current source with `PHASE_STATUS.md`, `UAT_TEST_PLAN.md`, `README.md`, `TECHNICAL_AUDIT.md`, `DEVELOPMENT_ROADMAP.md`, and deployment documents.
- [x] Record that the latest completed documented backend run is 70 passing; the later rerun stalled, browser UAT is not run, and production build is not verified.
- [ ] Verify current migration revision read-only against the specifically approved target database before deployment; no application DB query is authorized by this checklist.
- [x] Mark stale audit/roadmap text as historical and reconcile the current test baseline in README, deployment, UAT, and status documents.

## Phase A — Incident-centered victim relationships

- [x] Reuse existing victim, incident-victim, audit, search, encryption, and permission structures; no migration planned.
- [x] Show linked victims on Incident Details only to users with existing victim view/search permission; retain masking.
- [x] Search existing victims using the existing protected exact-match API and allow an explicit link.
- [x] Allow explicit victim creation from an incident and persist the new profile/link together where possible.
- [x] Allow incorrect link removal only for existing victim-edit permission and audit the action.
- [x] Show incident-specific link/unlink history without exposing sensitive values.
- [x] Add synthetic API tests for links, duplicate links, unlink authorization, history, masking, and restricted roles.
- [x] Run Python compilation; the full backend suite is blocked until the isolated PostgreSQL endpoint is available and verified.
- [x] Run frontend TypeScript check; production build is blocked by sandbox `spawn EPERM`; browser UAT remains pending.

## Phase B — Role and workflow controls (business policy required)

- [ ] EFM management approves draft-edit ownership and editing rules after submission/closure.
- [ ] EFM management approves which existing role may reject, close, reopen, and confirm/reverse fraud classification.
- [ ] Decide whether record assignment is operationally needed; do not create a case-management workflow by default.
- [ ] Implement only approved backend enforcement and add allowed/denied tests for all five roles.

## Phase C — Import, reporting, and reference governance

- [ ] Records owner approves legacy workbook headers, status mappings, missing severity handling, currency rules, and duplicate policy.
- [ ] Exercise import preview/commit on a sanitized workbook in an isolated database; assess large-preview/error-download usability.
- [ ] Add supported report filters to the UI and agree which historical victim/entity/indicator reports are required.
- [ ] Approve audited reference correction/deactivation behavior that preserves historical interpretation.

## Phase D — Security and production acceptance

- [ ] Resolve key custody, recovery, and rotation; assess legacy plaintext; define database-backed audit integrity controls.
- [ ] Resolve login abuse protection, session hardening, password-reset session revocation, TLS/headers, and safe logging.
- [ ] Complete role-based browser UAT, successful production build, backup/restore rehearsal, and release-specific migration review.
- [ ] Obtain security, privacy, architecture, records, business, and operations sign-off before live data.

## Current implementation increment

- Status: Phase A code complete; verification remains blocked on isolated test database availability and successful production build.
- Schema/migrations: none planned for the initial victim-detail increment.
- Business decisions: Phase B remains explicitly unapproved and will not be guessed.

## Existing role/action baseline (source: `backend/app/core/permissions.py`)

| Action | Officer | Supervisor | Manager | System Administrator | Read-only |
|---|---|---|---|---|---|
| Register incident | Yes | No | No | No | No |
| Submit own draft | Yes (registrant only) | No | No | No | No |
| Edit incident | Yes | Yes | No | No | No |
| Review/status change and fraud confirmation | No | Yes | Yes | No | No |
| View full incident | Yes | Yes | Yes | No (redacted oversight only) | Yes |
| Create/link victim | Yes | Yes | No | No | No |
| View/search victim | Search only | Yes | Yes (masked) | No | No |
| View sensitive victim fields | No | Yes | No | No | No |
| Edit/unlink victim | No | Yes | No | No | No |
| View reports / export records | No / No | Yes / No | Yes / Yes | No / No | Yes / No |

This records current grants; it does not endorse the shared reviewer authority. Manager/supervisor action boundaries, record ownership, and lifecycle rules still require business approval before changing permissions.

## Phase E — Type-coded incident references and management dashboard

- [x] Add a new forward-only migration 0006 for nullable fraud-type codes, per-type sequence counters, and retry-safe incident registration request keys. Migrations 0001–0005 remain unchanged.
- [x] Allocate `WEG-{CODE}-{sequence}` atomically in the incident transaction; retain existing/imported IDs and leave failed/uncommitted allocations reusable because they were never issued.
- [x] Add read-only ID preview and administrator-managed code configuration; reject duplicate codes and code changes after sequence allocation or incident use.
- [x] Keep the Clari5 EFM Alert ID manual/optional and the Responsible Branch optional; search/filter unassigned branch records and include them in dashboard branch breakdowns.
- [x] Extend authorized register CSV to the original Excel fields and append currency, responsible branch, and optional EFM Alert ID.
- [x] Add synthetic tests for concurrency, retry behavior, sequence 1000, new types, role restrictions, optional fields, and existing reference administration.
- [ ] Run new backend tests and migration 0005→0006 against the isolated PostgreSQL test database. The isolated service is not available in this environment; do not substitute the configured application database.
- [ ] Run frontend TypeScript and production build checks for this increment; complete browser UAT when the runtime is available.
- [ ] Records owner must approve codes for existing fraud types that were not explicitly assigned a code in business feedback. Do not infer abbreviations.
- [ ] Confirm dashboard financial formatting and responsive rendering in supported browsers.

### Phase E verification boundary

Source changes are implemented but not database-tested or release-verified. No migration was applied to any database. The only codes populated by the seed script for a fresh reference set are `SC`, `GC`, and `UD`, which are the explicit business examples; the other five existing types remain blocked for new entry until a records administrator enters approved codes.
