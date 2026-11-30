# EFM-FIR Implementation Checklist

This checklist tracks source-verified improvements for the existing incident-centered historical registry. It does not approve business-policy changes or production use.

## End-to-end business process assessment (2026-11-25)

- [x] Inspect current navigation destinations, protected routes, permission catalog, incident lifecycle APIs/services, entity/victim/indicator models and links, dashboard, reports, audit, references, users, system status, and the existing case-coordination workshop.
- [x] Document source-backed module purpose, current capabilities, overlaps, workflow map, role baseline, and registry-versus-case-coordination boundary in `END_TO_END_BUSINESS_PROCESS_ASSESSMENT.md`.
- [x] Retain separate People & Organizations and Victim Registry models and permissions; record why their roles and privacy requirements differ.
- [x] Keep the indicator registry/API and historical exact search; remove only the duplicate sidebar destination and provide contextual access.
- [x] Organize Incident Details around compact summary and permission-filtered panels; retain the existing functions and service contracts.
- [x] Connect the existing VictimIndicator relationship to victim profile display and exact-check/link actions using existing permissions; preserve masked values and record indicator association viewing without storing values.
- [x] Add a synthetic backend regression for the victim-to-indicator relationship and reveal permissions.
- [ ] Execute the victim-indicator API regression against a verified isolated PostgreSQL test database and complete role-based browser UAT.
- [ ] Obtain EFM/Records/Information Security/IAM approval for financial unknown-versus-zero semantics, date meanings, self-review/closure authority, department/task scope, evidence, and overdue escalation before implementing new case-coordination data or permissions.
- [ ] Complete browser and named-role UAT for navigation, incident panels, sensitive fields, relationships, and responsive/keyboard behavior.
- [ ] Implement department assignment, response/review, evidence, and overdue escalation only after approved workflow, access, records, and notification requirements are specified.

## Baseline and evidence

- [x] Inspect relevant API routes, services, schemas, permissions, models, frontend pages/routes, tests, migrations, and project documentation.
- [x] Compare current source with `PHASE_STATUS.md`, `UAT_TEST_PLAN.md`, `README.md`, `TECHNICAL_AUDIT.md`, `DEVELOPMENT_ROADMAP.md`, and deployment documents.

## Fraud type code entry compatibility

- [x] Allow authorized reference administrators to enter approved codes as `WEG-SC` or the legacy suffix form `SC`; normalize to the existing suffix storage so generated IDs remain `WEG-SC-001` without a schema change.
- [x] Keep code uniqueness canonical across prefixed and suffix forms, reject malformed hyphenated values, and retain existing code-locking once incident IDs have used the code.
- [x] Update Reference Data guidance and display; add API regression coverage for prefix normalization, duplicate aliases, malformed codes, preview generation, and updating an unused code.
- [ ] Run the new API regression against the isolated PostgreSQL test database and complete administrator browser UAT.

## Role and access control assessment

- [x] Inspect current role templates, permission catalog, request-time permission resolution, user-role assignment, relevant route dependencies, record-level incident rules, masking, audit, exports, navigation and existing business decisions.
- [x] Create source-based role assessment, proposed target role/permission model and staged implementation plan; include actual module/role matrices and maker-checker risks.
- [x] Record unresolved policy decisions; preserve all existing grants, roles, user assignments, database records and migrations.
- [ ] Obtain EFM/IAM/Information Security/Records Management approval before changing authorization behavior; perform read-only assignment inventory and isolated API/UAT verification before rollout.
- [x] Record the previously reported 70-test backend baseline as historical, not current Phase 4 evidence.
- [ ] Verify the migration revision read-only against the specifically approved target before deployment; no database access was authorized in this phase.
- [x] Clarify current verification and pending decisions in README, deployment, UAT, and status documents.

## Phase A — Incident-centered victim relationships

- [x] Reuse existing victim, incident-victim, audit, search, encryption, and permission structures; no migration planned.
- [x] Show linked victims on Incident Details only to users with existing victim view/search permission; retain masking.
- [x] Search existing victims using the existing protected exact-match API and allow explicit linking.
- [x] Allow explicit victim creation from an incident and persist the profile/link together where possible.
- [x] Allow incorrect victim-link removal only for existing victim-edit permission and audit the action.
- [x] Show incident-specific link/unlink history without exposing sensitive values.
- [x] Add synthetic API tests for links, duplicate links, unlink authorization, history, masking, and restricted roles.
- [x] Run Python compilation; backend suite remains dependent on a separately verified isolated PostgreSQL target.
- [x] Run frontend TypeScript check; production build and browser UAT status are recorded in Phase Status.

## Phase B — Role and workflow controls (business policy required)

- [ ] EFM management approves draft-edit ownership and editing rules after submission/closure.
- [ ] EFM management approves which existing role may reject, close, reopen, and confirm/reverse fraud classification.
- [ ] Decide whether record assignment is operationally needed; do not create a case-management workflow by default.
- [ ] Implement only approved backend enforcement and add allowed/denied tests for all five roles.

## Phase C — Import, reporting, and reference governance

- [ ] Records owner approves legacy workbook headers, status mappings, missing severity handling, currency rules, and duplicate policy.
- [ ] Exercise import preview/commit on a sanitized workbook in an isolated database; assess large-preview/error-download usability.
- [x] Add supported report filters to the UI and existing historical victim/entity/indicator/cross-incident reports.
- [ ] Approve audited reference correction/deactivation behavior that preserves historical interpretation.

## Phase D — Security and production acceptance

- [ ] Resolve key custody, recovery, and rotation; assess legacy plaintext; define database-backed audit integrity controls.
- [ ] Resolve login abuse protection, session hardening, password-reset session revocation, TLS/headers, and safe logging.
- [ ] Complete role-based browser UAT, backup/restore rehearsal, and release-specific migration review.
- [ ] Obtain security, privacy, architecture, records, business, and operations sign-off before live data.

## Phase E — Type-coded incident references and management dashboard

- [x] Add a new forward-only migration 0006 for nullable fraud-type codes, per-type sequence counters, and retry-safe incident registration request keys. Migrations 0001–0005 remain unchanged.
- [x] Allocate `WEG-{CODE}-{sequence}` atomically in the incident transaction; retain existing/imported IDs and leave failed/uncommitted allocations reusable because they were not issued.
- [x] Add read-only ID preview and administrator-managed code configuration; reject duplicate codes and code changes after sequence allocation or incident use.
- [x] Keep the Clari5 EFM Alert ID manual/optional and Responsible Branch optional; search/filter unassigned branch records and include them in dashboard branch breakdowns.
- [x] Extend authorized register CSV to the original Excel fields and append currency, responsible branch, and optional EFM Alert ID.
- [x] Add synthetic tests for concurrency, retry behavior, sequence 1000, new types, role restrictions, optional fields, and existing reference administration.
- [ ] Run new backend tests and migration 0005→0006 against isolated PostgreSQL; never substitute the configured application database.
- [x] Frontend TypeScript and production build pass in the current Phase 4 increment; named-account browser UAT remains pending.
- [ ] Records owner must approve codes for existing fraud types that were not explicitly assigned a code. Do not infer abbreviations.
- [ ] Confirm dashboard financial formatting and responsive rendering with business users.

## Phase F — Connected historical workspace and Phase 4 usability

- [x] Move unified historical search to a dedicated role-gated Historical Intelligence page; preserve existing exact-match and masking controls.
- [x] Connect dashboard repeat-association shortcut to the shared-record history report.
- [x] Add UTC report generation timestamps to CSV responses, filenames, and user feedback; expose the response header through CORS.
- [x] Maintain currency-separated monthly recovery reporting and direct/indirect relationship descriptions.
- [x] Add a module-level checklist and reconcile documentation about implemented versus verified behavior.
- [ ] Complete role-based search/profile/report walkthrough and reconcile dashboard outputs against approved source records.
- [ ] Complete browser UAT; no browser automation is configured.
- [ ] Run database-backed report/RBAC regression suite against an explicitly verified isolated PostgreSQL test database. Database access was prohibited for this phase.

## Phase G — Operational excellence and business acceptance

- [x] Historical Intelligence clears previous results and resets pagination when search criteria or record type changes, preventing stale results from being mistaken for the new query.
- [x] Registration uses explicit Save as draft / Submit incident actions, displays their pending state separately, clarifies EFM-generated ID versus manually supplied Clari5 reference, and shows existing backend recovery validation beside the financial fields.
- [x] Standardize display formatting for date-only values in incident registry, details, dashboard, intelligence and entity/indicator profile summaries.
- [x] Reference deactivation/channel removal now asks for confirmation; successful saves are acknowledged and failed creates retain typed values.
- [x] Remove the duplicate affected-branch metric from the expanded dashboard status section.

## Phase H — Phase 5.3 business workflow integration

- [x] Return registrar user ID in the incident API projection and use stable ID comparison for draft-submit action visibility; backend remains the source of authorization.
- [x] Add API regression assertions that a created incident returns the authenticated registering user's ID.
- [x] Inspect export, dashboard, profile navigation, and reference query paths; record validation boundaries in Phase Status/UAT.
- [ ] Run lifecycle, report, dashboard, reference, and RBAC API workflows against a verified isolated PostgreSQL target.
- [ ] Complete named-role browser walkthrough and reconcile dashboards/exports to the synthetic UAT dataset.

## Phase I — Management dashboard drill-down

- [x] Link registered incident and individual status metrics to the existing Incident Registry.
- [x] Carry active dashboard filters into the registry URL and initialize registry controls from those parameters.
- [ ] Verify in browser that displayed counts and resulting records reconcile for each status and filter combination.
- [x] Prepare synthetic officer/supervisor/manager/administrator/read-only UAT scenarios without inserting test data into any database.
- [x] Prepare concise decision requests for occurrence dates, victim-name search, entity/indicator unlinking, record ownership/reviewer authority, and legacy import rules.
- [x] Record source-inspected business workflow and usability gaps by existing module in `PHASE_5_BUSINESS_REVIEW.md`.
- [ ] EFM business owners approve or defer the five decisions in `BUSINESS_DECISIONS_FOR_ACCEPTANCE.md`.
- [ ] Execute role-specific end-to-end UAT, including generated ID, optional alert/branch, victim/entity/indicator links, reports, dashboard reconciliation, reference administration, and audit history.
- [ ] Confirm active/inactive reference behavior and historical labels with actual approved reference rows in an authorized UAT environment.
- [ ] Run backend integration/regression tests against an explicitly verified isolated PostgreSQL test database; this phase has not accessed any database.
- [ ] Complete browser UAT and record actual outcomes; no automated browser harness is configured.

## Current role/action baseline (source: `backend/app/core/permissions.py`)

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

This describes current grants; it does not endorse shared reviewer authority. Manager/supervisor action boundaries, record ownership, and lifecycle rules require business approval before changes.

## Phase 4 verification boundary

- Source and documentation refinements are complete for this increment. Python compilation, `npx tsc -b`, and `npm run build` passed; Vite transformed 2,310 modules.
- Backend integration tests and browser UAT were not run. This phase explicitly prohibited database access; no operational or test database was connected.
- No schema, migration, permission, or application-data change was made in this phase.
- See `UAT_TEST_PLAN.md` and `DEPLOYMENT_READINESS.md` for pending verification and production blockers.

## Dashboard reliability follow-up (2026-11-17)

- [x] Align monthly financial SQL projection with response mapping; keep month and currency grouping intact.
- [x] Add regression cases for multi-currency/month loss and recovery, shared API filters, and branch distribution including unassigned records.
- [x] Add supported chart drill-downs and prevent stale recent-incident rows during filter refresh.
- [ ] Run backend tests and API requests against the isolated `TEST_DATABASE_URL`; it is not configured in this environment.
- [ ] Complete browser walkthrough of chart drill-down filter initialization.

## Dashboard business usability (2026-11-17)

- [x] Simplify headline KPIs and remove repeated submitted/awaiting-review figures from the secondary summary.
- [x] Clarify date/category/type/channel/branch filters and improve month labels, filter-aware empty states, and reference-load retry handling.
- [x] Link recent incident references to details and clarify existing queue semantics without adding workflow states.
- [x] Re-run Python compilation, TypeScript check, production build, and diff check.
- [ ] Run dashboard API aggregation/filter tests and browser walkthrough with a verified isolated test database and synthetic records.

## Phase 6.1 navigation clarity (2026-11-17)

- [x] Match sidebar entries to implemented routes and inspect existing permission visibility.
- [x] Add concise business-purpose descriptions while preserving existing paths, labels, and visibility rules.
- [x] Clarify distinct purpose of People & Organizations, Victim Registry, and Historical Intelligence without merging modules.
- [x] Verify TypeScript, production build, and diff whitespace.
- [ ] Confirm expanded/collapsed/mobile navigation and role-specific menu visibility in browser UAT.

## Sidebar compactness follow-up (2026-11-17)

- [x] Remove visible descriptions from expanded and mobile sidebar links while retaining icon and module name.
- [x] Preserve collapsed-sidebar tooltip text and screen-reader names.
- [x] Preserve routes, icons, labels, and permission-based visibility.
- [x] Run TypeScript check, production build, and diff check.
- [ ] Verify expanded/collapsed/mobile layouts in browser UAT.

## Fixed sidebar layout (2026-11-17)

- [x] Pin desktop sidebar to the viewport and keep the main pane as the independent scroll area.
- [x] Move collapse/expand and confidentiality controls to the top; provide equivalent top close/privacy controls in the mobile drawer.
- [x] Preserve menu destinations, visibility rules, collapsed behavior, and accessibility labels/tooltips.
- [x] Run TypeScript, production build, and diff checks.
- [ ] Verify long pages and no overlap in desktop/mobile expanded/collapsed UAT.

## Reusable entity and indicator relationships

- [x] Reuse the existing many-to-many association between people/organizations and historical indicators; do not add tables or permissions.
- [x] Show permission-filtered indicators in entity profiles and allow authorized users to link existing entities from indicator profiles.
- [x] Exact-check indicator values before explicit creation/linking; show matching records and prevent duplicate associations.
- [x] Audit association changes without recording raw indicator values; preserve masked responses.
- [x] Add API regression coverage for cross-incident reuse, duplicate links, access control, audit, and masking.
- [ ] Run API regression tests against a verified isolated PostgreSQL database and complete browser walkthrough.

## Incident registration and detail usability

- [x] Inspect the registration form, incident detail sections, status history, audit excerpt, and existing backend lifecycle permissions.
- [x] Clarify draft pending-submission state, missing optional information, related-incident relationship context, and audit action labels.
- [x] Confirm registration already supports required/optional fields, server-assigned registrar and incident ID, draft/submit, and optional post-save relationship linking; preserve the existing behavior.
- [x] Add end-to-end UAT cases for officer registration/linking and reviewer/manager detail access.
- [ ] Complete browser UAT and database-backed lifecycle verification using an approved isolated test database.

## Historical Excel import empty-cell handling

- [x] Inspect workbook parsing, row validation, transaction behavior, import UI/result, incident and financial schema, audit metadata, and normal post-import editing.
- [x] Implement complete/incomplete/rejected row outcomes; import storable rows alongside rejected rows; preserve missing source values as NULL; show `Imported with no value` only with source-missing provenance; capture batch/row/importer provenance; retain normal authorized editing.
- [x] Add forward-only Alembic migration `0007_nullable_historical_import_values.py` for nullable incident and financial fields. It adds no tables or backfill. Migration is created but not applied; migrations 0001–0006 are unchanged.
- [x] Add synthetic regression coverage for complete imports, missing data, mixed valid/invalid rows, duplicate source records, audit provenance, and post-import editing/submission controls.
- [x] Python compilation, TypeScript check, frontend production build, and `git diff --check` pass.
- [ ] Run migration and database-backed tests after verifying the isolated PostgreSQL endpoint. It timed out at `localhost:54329`; no application database was accessed.
- [ ] Complete browser UAT for preview, partial import summary, editing, and role restrictions.

## Excel import column mapping and completion

- [x] Detect common header alternatives and return confidence/ambiguity, populated-row counts, and every source column for review.
- [x] Support explicit per-column mapping to incident fields; absent fields remain unmapped and are handled by existing incomplete-import rules.
- [x] Require explicit confirmation before populated unmapped columns are excluded; reject duplicate destination mappings and revalidate after mapping changes.
- [x] Add reusable per-user browser mapping templates based on headers; store no workbook row values and keep backend import authorization authoritative.
- [x] Require a preview fingerprint at commit; bind it to file content, currency override, selected mappings, validated rows, and reference resolutions.
- [x] Add downloadable preview and post-import row-result CSVs with formula-injection protection, including row numbers, outcome, missing fields, and reasons.
- [x] Add a backend-filtered registry view for incomplete imported incidents so authorized users can locate, open, edit, and continue them through existing workflow controls.
- [x] Add synthetic API regression cases for aliases, mapped preview values, preview/commit consistency, duplicate mapping/import protection, partial rows, exclusion confirmation, audit provenance, and incomplete-record filtering/editing.
- [ ] Execute mapping/import API scenarios against the verified isolated PostgreSQL database and complete browser UAT.

## Incident detail import-provenance regression

- [x] Fix full-scope incident detail construction to populate import fields from existing audit provenance exactly once.
- [x] Preserve imported provenance and the existing oversight redaction behavior.
- [x] Add regression assertions for imported details, manually registered details, and manual records with missing optional values.
- [ ] Run detail/import API regressions against the verified isolated PostgreSQL database; the test endpoint is currently unreachable.

## Incomplete-import incident-list regression

- [x] Inspect the list endpoint, list query, incident/financial models, audit import provenance, response schema, and registry filter controls.
- [x] Fix the correlated financial-completeness subquery so it remains valid alongside the list projection's FinancialImpact join.
- [x] Add API regression coverage combining incomplete-import filtering with status, sorting, pagination, and ordinary status-filtered listing.
- [ ] Execute the API regression and full backend suite against a verified isolated PostgreSQL database; `localhost:54329` is currently unreachable.

## Victim registration sensitive-data protection failure

- [x] Trace victim registration through HMAC duplicate lookup, field encryption, transaction commit, and the safe 503 exception handler.
- [x] Resolve backend `.env` from the code location so Uvicorn working directory does not silently change configuration loading.
- [x] Add safe server diagnostics and a user-facing action message without logging/displaying keys or submitted personal data.
- [x] Add a synthetic API regression for missing encryption/HMAC keys and no persistence.
- [ ] Run the regression and victim registration end-to-end against verified isolated PostgreSQL; the configured test port is unreachable.
- [x] Confirmed the configured key values fail the minimum-length check without displaying them; `.env` is ignored and not tracked by Git.
- [x] Performed a read-only inventory: zero victims and zero HMAC-indexed victim/entity-identifier/historical-indicator rows in the currently configured database.
- [x] Added startup rejection of missing, short, and placeholder keys; preserved fail-closed crypto behavior.
- [x] Documented key generation, persistence, restart, and continuity risks in Windows/database setup and `.env.example`.

## Historical Excel reference-name normalization

- [x] Match category, subtype, status and branch names case-insensitively and tolerate punctuation-only differences when exactly one approved reference matches.
- [x] Reject ambiguous normalized matches and do not create or infer reference values.
- [x] Add synthetic regression coverage for hyphen variants of an approved category and status.
- [ ] Run import API tests against a verified isolated PostgreSQL database; no destructive fixture was run in this increment.

## Alembic migration chain reproducibility

- [x] Freeze revision `0001` as baseline DDL from its original revision instead of importing live ORM metadata.
- [x] Freeze revision `0005` DDL for tables created by that revision; retain guarded column/constraint/index additions.
- [x] Correct revision `0006` constraint-name detection for SQLAlchemy naming-convention expansion; preserve both named uniqueness and check rules.
- [x] Align ORM nullability annotations for fraud type/status references with migration `0007` nullable historical values.
- [x] Add schema comparison coverage for tables, columns/nullability, PK/unique/check/FK/indexes, revision head and duplicate constraint names.
- [x] Add disposable PostgreSQL chain verification with synthetic record preservation from revision `0004`.
- [x] Compile Python and inspect Alembic history/head (`0007`). Isolated PostgreSQL 18 migration chain completed to head; runtime-role connectivity and API health endpoints passed.
- [ ] Verify on PostgreSQL 16 UAT-equivalent before release. Full backend suite was executed but is not green (109 passed, 9 pre-existing functional expectation/fixture failures); see `PHASE_STATUS.md` for details.

## Increment 15 operational workflow source update

- [x] Add immutable-user-ID self-review/self-confirmation guards without changing role grants.
- [x] Allow manual recipient selection when no effective Fraud Type ownership mapping exists; retain assignment-authorized, reasoned handling for routes outside configured/conflicting ownership.
- [x] Add request-scoped summary and CSV reporting using existing permissions and department scope.
- [x] Add request-queue filtering by a user-selected due-through date without setting an SLA threshold.
- [ ] Complete PostgreSQL, authenticated browser, named-role, scanner, and UAT acceptance; these require an approved isolated database and accounts. See `INCREMENT_15_IMPLEMENTATION_STATUS.md`.

## Increment 16

- [x] Include active status in the Department User selector API contract and show loading, retryable error, and no-active-department states.
- [x] Show primary/supporting Fraud Incident Types from the authoritative effective-dated ownership records in Department administration.
- [x] Reuse the same Fraud Type ownership editor and history from the Department details and Fraud Incident Types views.
- [x] Preserve request-assignment plus active-membership authorization; ownership does not create incident access.
- [ ] Verify PostgreSQL integration, authenticated UI, named roles, evidence scanner, and controlled UAT. Not performed in Increment 16.
