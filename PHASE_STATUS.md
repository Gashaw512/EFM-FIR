# EFM-FIR Status

## Current product scope

EFM-FIR is a standalone manual incident registry and historical information service for the Enterprise Fraud Management Division. Clari5 remains the bank's separate monitoring and investigation platform. EFM-FIR does not monitor or block transactions.

Implemented modules include authentication and user administration, incident registration/review, historical XLSX/CSV import, incident search and details, dashboard, incident CSV reports, reference data, audit trail, entity and victim profiles, and historical indicator lookup.

## Latest verification

Recorded during the latest registry usability review:

- Backend Python compilation: passed.
- Backend automated suite: latest completed run **70 passed** against an isolated PostgreSQL test database, including channel/branch filters and invalid date range coverage. The rerun for this UI-only refinement stalled before producing test output and was interrupted; it is not a passing run.
- Frontend TypeScript check: passed.
- Frontend production build: **not verified**. The latest `npm run build` reached Vite but esbuild failed to start with `spawn EPERM`.
- Browser walkthrough: not run; browser automation is not configured.
- Configured application database: not queried during this review. Its last recorded read-only revision was `0005 (head)`; confirm the intended production database and revision through the release procedure before migration work.
- No migrations or configured application records were changed during this review.

Earlier isolated verification exercised migration 0004 to 0005 and recorded preservation of a synthetic incident. Do not treat that as production migration approval.

## Production blockers

1. Incident assignment is not implemented. `assigned_officer_id` exists, but there is no assignment endpoint/UI or assignment-scoped review queue.
2. Managers and supervisors share incident review rights. Both can close/reject incidents and confirm/reverse fraud classification; no separate final approval permission is present.
3. Officer and supervisor incident edits are not restricted by ownership, assignment, or incident status. Current permitted editors can modify other users' records and closed/rejected records.
4. Reference maintenance is partial: categories, types, branches, and channels can be added/configured, but category/type/branch correction or deactivation is not available. Status transitions and severity are fixed by application rules.
5. Reports cover incident/grouped summaries; entity/indicator history and victim-history reporting are not implemented.
6. Validate the historical Excel import against the bank-approved workbook, including status mapping, missing historical severity, duplicate rules, and attribution before importing operational records.
7. Security and operations work remains: login rate limiting/MFA/SSO, hardened browser session design, key rotation/recovery, review of legacy plaintext fields, tamper-evident audit protection, production logging/monitoring, backups/restores, reverse proxy/TLS/CSP, and disaster recovery.
8. Named-role browser acceptance, approved reference values, owner-supplied logo, and bank security/privacy/architecture approvals remain outstanding.

## Current type-coded ID and dashboard increment

- Source now supports type-based IDs `WEG-{approved code}-{sequence}` with a per-fraud-type atomic counter, a read-only preview, database uniqueness, and retry-safe registration keys. Existing incident IDs and imported IDs are not rewritten.
- New forward-only Alembic revision 0006 is present but has **not** been applied or tested against a database in this increment. Revisions 0001–0005 were not modified.
- EFM Alert ID remains manual and optional in the existing `external_reference` field. Responsible Branch remains optional in the existing `branch_id` field. Missing branch records are included in the branch chart and can be filtered explicitly.
- Reference administration now supports creating and updating/deactivating/reactivating fraud types, subtypes, and branches; active reporting channels can be maintained. Hard deletion is not offered. Severity and workflow statuses remain controlled pending business approval.
- The incident CSV uses the original registration columns, includes generated IDs and control-gap data, and appends currency, responsible branch, and EFM Alert ID.
- Only `SC`, `GC`, and `UD` were explicitly provided as approved codes. Other existing fraud types remain unconfigured; administrators must enter the records owner's approved codes before registration is enabled for them.
- New backend tests, migration verification, frontend checks, and production build for this increment are pending. The isolated test PostgreSQL service at `localhost:54329` was unreachable and `TEST_DATABASE_URL` was not configured in this environment. No configured application database was accessed.

## Recent role-flow changes

- Draft submission is restricted to its registering user; reviewers cannot bypass that action through a direct status change.
- Officers may search victims using an exact protected identifier but cannot browse the full victim directory.
- Whitespace-only incident descriptions and status/intelligence review reasons are rejected by validation.
- Incident details now show authorized entity and indicator links plus related historical incidents. Users can search and explicitly link existing profiles/indicators or add a new indicator for the current incident; no profile is created from incident text.
- Identifier values in incident details remain masked unless the user has the indicator reveal permission. Revealed values generate an audit event.
- Entity names and aliases can identify possible matches but do not alone block a profile; duplicate protected identifiers still block duplicate entity creation. Indicators retain type-specific normalized matching.
- Navigation now labels the modules “People & Organizations” and “Identifiers & Indicators.”
- Incident Registry search now runs when submitted instead of on each keystroke; channel and branch filters use existing reference data, and reversed date ranges are explained before results are requested.
- Incident detail linking now lets users search for an existing entity before entering the association source, labels its current association status, and confirms indicator linking without implying a finding. This frontend-only refinement passed the TypeScript check; browser behavior remains unverified.
- Victim relationships are now included in Incident Details when the existing victim view/search permission is present. Incident-based victim creation and its link are saved in one API transaction, and existing `victim.edit` permission gates audited unlinking. Victim fields follow the existing masking permission; administrator oversight receives no victim association data. New API tests cover duplicate links, access differences, encrypted storage, history, unlink authorization, and invalid-incident atomicity. These newly added tests have **not run** because the isolated PostgreSQL test endpoint (`localhost:54329`) is unreachable in this environment.
- Verification for this increment: Python compilation passed; TypeScript check passed; `git diff --check` passed with only Git line-ending notices. Production build remains unverified because Vite/esbuild failed to spawn (`EPERM`). Browser UAT remains pending. No migration or database operation was performed.

No permission grants were expanded and no schema changes were made.

## Business usability refinement (2026-11-17)

- Incident registration is organized into identification, incident information, financial information, control information, and related historical records. Related profiles remain optional and are linked explicitly after the incident is saved; registration does not auto-create profiles.
- The existing `Incident.detailed_description` and `FinancialImpact.total_exposure` fields are now captured, editable, shown in details, and included in the incident CSV. Currency changes require explicit replacement values for exposure, loss, and recovery. No migrations or permission changes were made.
- Reports now expose existing date, fraud type/subtype, responsible branch (including unassigned), status, severity, and channel filters and include a branch grouped summary. Dashboard primary metrics were simplified to four management counts, with secondary counts under an expandable section.
- Authorized incident readers with `audit.view` can jump to audit entries filtered to the incident reference.
- Verification in this increment: `python -m compileall -q app tests` passed; `npm run build` passed (TypeScript and Vite production build); `git diff --check` passed with line-ending notices. Backend tests were not run because `TEST_DATABASE_URL` is not configured, and the test fixture destructively rebuilds its target schema. No database or migration operations were run. Browser testing was not run.

### Business gaps requiring follow-up

1. The current non-null `incidents.incident_date` is set equal to detection date on create. A distinct optional occurrence date cannot be represented reliably without a forward schema change or an explicitly approved interpretation; keep this unresolved pending records-owner decision.
2. Entity, victim, and indicator historical association reports are not implemented. Current reports cover incident and grouped incident summaries only.
3. Reference values use native dropdowns rather than searchable selects. Searchable controls and browser usability should be validated with actual approved reference-list sizes before adding a UI dependency.
4. Unsaved sensitive incident data is not persisted across navigation. Avoid browser storage persistence unless the bank approves its handling and session-clearing rules.
5. Current tests cover the new financial/detail/report paths but remain unexecuted until an isolated PostgreSQL test target is configured and verified.

## Historical information retrieval increment (2026-11-17)

- Incident Details now has section navigation for incident information, currency-specific financial information, linked victims, people/organizations, indicators, related incidents, status history, and permission-gated audit history. Existing server-side redaction remains the source of truth.
- Incident Registry now includes a unified search panel that dispatches to existing APIs by record type. Incident ID/alert/description uses incident search; entity identifiers/names use protected exact search only for roles already granted sensitive entity search; victim search uses protected exact identifiers where permitted, otherwise victim references; indicators use type-specific exact matching. Results link to profile or incident pages. Victim name search is not supported by the current protected search index.
- Added audited CSV history exports for victim associations, entity associations, indicator associations, and shared records across incidents. Exports require the existing report and export permissions plus the relevant existing module read permissions. They omit victim PII, omit entity identifiers/notes, mask indicator values, and cap each relationship result at 20,000 rows with a 413 response if filters are too broad. No permissions were added.
- Added currency filtering to incident listings and report exports. Currency filtering uses existing financial impact rows and never combines currencies.
- Added [DATE_MODEL_RECOMMENDATION.md](DATE_MODEL_RECOMMENDATION.md). It proposes additive occurrence date range/precision fields but no schema change was created or applied; the current required `incident_date` remains unchanged.
- Backend compilation and frontend production build passed after this increment. Regression tests were added for historical exports, protected values, shared-record reporting, permissions, and currency filters, but were not run because `TEST_DATABASE_URL` is not configured. Browser UAT was not run. No database or migration commands were run.

### Remaining workflow gaps

- Victim name search requires a protected HMAC index and a reviewed data migration/backfill. Do not scan/decrypt all victim names at request time.
- Entity and indicator unlinking endpoints are not present. Victim unlinking is already permission-checked and audited. Do not add entity/indicator unlink behavior until association-history retention and the existing permission grant are approved.
- Reference controls remain native dropdowns/type-ahead; a custom searchable selector has not been added. Test actual reference-list size with officers before adding complexity.
- Historical relationship exports and unified search need isolated PostgreSQL API tests and role-based browser UAT before business use.

## Connected historical workspace refinement (2026-11-17)

- Moved unified record search from the Incident Registry into a dedicated, role-gated **Historical Intelligence** navigation page. Incident searches support date, category, subtype, status, and responsible-branch filters, including unassigned branch records. Entity, victim, and indicator searches continue to use their existing permission-dependent methods; sensitive identifiers remain exact-match only.
- Added a monthly recovery-by-currency dashboard table and a matching authorized CSV report. Recovery and loss remain grouped by currency.
- Indicator search results now label direct incident links and links found through profiles only when the user has the corresponding entity/victim visibility permission. Indicator profile links lead to incident and authorized profile records.
- Incident Details now includes a recent, read-only audit excerpt for users with `audit.view`. The API supports exact `record_ref` filtering; the full Audit Trail remains authoritative and remains linked from the details page.
- Added [ASSOCIATION_UNLINK_POLICY_RECOMMENDATION.md](ASSOCIATION_UNLINK_POLICY_RECOMMENDATION.md). Entity and indicator link removal remains unavailable pending management approval of role authority and inactive-link history. No permission grant was added.
- Re-reviewed [DATE_MODEL_RECOMMENDATION.md](DATE_MODEL_RECOMMENDATION.md). Keep its proposed meanings and additive occurrence-date model pending the records owner's approval; no historical dates were reinterpreted.
- Verification for this increment: Python compilation, TypeScript check, and Vite production build passed. Backend tests were not run because the isolated PostgreSQL target is not configured in the environment; browser UAT was not run. No database or migration operation was performed.

## Phase 4 business usability and management intelligence (2026-11-17)

- Added report generation timestamps to CSV response headers and surfaced the timestamp in download filenames and completion feedback. The API timestamp header is exposed to the configured frontend origin through CORS.
- Added a dashboard route into the shared-record historical report so managers can move from repeat-association context to its authorized export without hunting through report options.
- Added `IMPLEMENTATION_CHECKLIST.md` as the current module-by-module completion and follow-up register. README/UAT/deployment docs distinguish code present from work verified and business approval still required.
- No database was accessed, no migration was applied or changed, and no role/permission grant was changed.
- Verification for this increment: `python -m compileall -q app tests` passed; `npx tsc -b` passed; `npm run build` passed (Vite transformed 2,310 modules and emitted production chunks). `git diff --check` passed with only LF/CRLF notices. Backend tests were intentionally not run because this request explicitly prohibited database access; browser UAT was not run because no browser automation is configured. No operational or test database was connected.

## Phase 5 operational excellence and business acceptance preparation (2026-11-17)

- Historical Intelligence now clears prior results and resets pagination when its record type or search criteria change, avoiding stale result lists during a new search.
- Prepared [BUSINESS_DECISIONS_FOR_ACCEPTANCE.md](BUSINESS_DECISIONS_FOR_ACCEPTANCE.md) with recommendations and explicit approval questions for date semantics, protected victim-name search, entity/indicator unlinking, role/record ownership, and legacy imports.
- Added synthetic end-to-end acceptance scenarios to `UAT_TEST_PLAN.md`, including optional branch/Clari5 fields, relationships, exact indicator search, dashboard reconciliation, reports, reference administration, role restrictions, and audit review.
- No permission, database schema, migration, or application data changed. No database was accessed.
- Verification: `python -m compileall -q app tests` passed; `npx tsc -b` passed; `npm run build` passed (Vite transformed 2,310 modules); `git diff --check` passed with only line-ending notices. Backend tests and browser UAT were not run. The frontend package has no test script; the search-result change is listed as a browser UAT scenario. No database was accessed.

## Phase 5.2 end-to-end workflow refinement (2026-11-17)

- Incident registration now uses explicit Save as draft and Submit incident actions; the selected action directly determines the backend `action`, avoiding the previous ambiguity of a status dropdown paired with separate buttons. The UI displays the correct pending label for the chosen action, clarifies the external Clari5 reference, and surfaces the existing loss/recovery validation inline.
- Date-only displays use a shared UTC-safe day/month/year formatter across the registry, details, dashboard, Historical Intelligence, and entity/indicator summaries. The dashboard no longer repeats affected branches in both primary and secondary KPI areas.
- Reference deactivation and reporting-channel removal require confirmation. Success is announced, and unsaved create values are retained when an API save fails.
- Added Phase 5.2 synthetic browser acceptance scenarios to `UAT_TEST_PLAN.md`. No backend API, permission, database schema, migration, or application data was changed.
- Verification: `python -m compileall -q app tests` passed; `npx tsc -b` passed; `npm run build` passed (Vite transformed 2,310 modules); `git diff --check` passed with only line-ending notices. Backend pytest was not run because `TEST_DATABASE_URL` is unset and its fixture rebuilds the target schema. Browser UAT remains pending; there is no frontend automated test runner. No database was accessed.

## Phase 5.3 workflow integration (2026-11-17)

- Incident list/detail API projections now include `registered_by_user_id`. The Incident Details page uses this stable identity to show draft submission only to the registering account instead of comparing mutable/display names. The backend submit endpoint still enforces registrant ownership and `incident.create` permission.
- Added regression assertions for the returned registrar ID. No permissions, database schema, migration, or records changed.
- Source review confirmed dashboard filters are applied in the shared database query builder; financial and monthly trends group by currency; report filters map detection-date, type/subtype, status, channel, severity, branch and currency; history exports require report/export plus relevant module read permissions and mask/omit sensitive fields. These are code-path observations, **not executed report or dashboard reconciliation**.
- Profile/incident links are present in both directions where current response models expose associations. No browser walkthrough was performed.
- Verification: `python -m compileall -q app tests` passed; `npx tsc -b` passed; `npm run build` passed (Vite transformed 2,310 modules). Backend pytest was not run because `TEST_DATABASE_URL` is unset; no database was accessed. Browser UAT and actual dashboard/report reconciliation were not run. See Phase 5.3 cases in `UAT_TEST_PLAN.md`.

## Dashboard drill-down refinement (2026-11-17)

- Registered, submitted, under-review, pending-approval, closed, rejected, and under-investigation dashboard counts now link to the existing Incident Registry. Dashboard date, category/type, channel, severity, branch (including unassigned), and status filters are carried to the registry and initialized in its controls.
- Dashboard chart series now open the Incident Registry with matching month, fraud category, severity, status, channel, or branch filters. Recent-incident results clear during filter changes instead of retaining potentially misleading rows.
- Fixed the `/api/dashboard/charts` monthly financial-loss mapping. Its shared SQL projection returns four values (month, currency, loss, recovery); both financial response lists now explicitly map the four-column projection and remain currency-separated.
- Added regression tests for multi-month/multi-currency financial charts and cross-endpoint filter consistency. No schema, migration, permission, or application data changes. Database-backed tests, direct API requests, and browser walkthrough remain pending because no isolated test database is configured in this environment.
- Verification for this increment: Python compilation passed; TypeScript check passed; production build passed (2,310 modules); `git diff --check` passed. Backend pytest and direct HTTP 200 verification were not run because `TEST_DATABASE_URL` is unset and the test fixture recreates its target schema. Browser walkthrough was not run; the frontend has no browser test runner configured.

## Dashboard business usability refinement (2026-11-17)

- Reordered the headline measures around registered, submitted, under-review, and reviewer-confirmed incidents. Removed repeated submitted/awaiting-review measures from the secondary figures; retained branch, victim, severity, terminal/open status, and follow-up totals below.
- Clarified filter labels, formatted monthly chart/table labels as month and year, and made chart empty states reflect the active filters. Reference-data request failures now reach the dashboard error state and retry action.
- Recent incident IDs now open details. Existing supported chart drill-downs remain filter-aware. Work queues use clearer EFM-FIR wording and state that due-date entries do not indicate completed follow-up.
- Verification: Python compilation, TypeScript check, production build (2,310 modules), and `git diff --check` passed. Backend pytest, live API/dashboard reconciliation, and browser UAT remain unverified because `TEST_DATABASE_URL` is unset and no browser runner is configured. No database or permission changes were made.

## Phase 6.1 navigation and module usability (2026-11-17)

- Added short descriptions to each existing sidebar entry so users can distinguish incident registration, reusable profile directories, historical search, reporting, reference maintenance, audit, administration, and system health.
- Kept People & Organizations and Victim Registry separate, and clarified Historical Intelligence as cross-record search. Sidebar paths and role-based visibility rules are unchanged; descriptions reflect implemented pages and do not present Clari5 detection/alert management as EFM-FIR functionality.
- Collapsed sidebar entries retain descriptive tooltips and accessible names. Expanded/mobile navigation is vertically scrollable to accommodate descriptions.
- Verification: TypeScript check and production build passed (2,310 modules); `git diff --check` passed with line-ending notices. Route/role behavior was source-inspected; interactive browser verification remains pending.

## Sidebar compactness follow-up (2026-11-17)

- Removed visible explanatory lines from expanded and mobile sidebar items; each now shows only its existing icon and module name.
- Kept descriptions in navigation metadata for collapsed-sidebar tooltips and accessible names. Labels, destinations, icons, role predicates, and navigation behavior are unchanged.
- Verification: TypeScript, production build, and diff checks passed. Browser confirmation remains pending.

## Fixed sidebar layout (2026-11-17)

- The desktop sidebar is fixed to the viewport. The main content pane has its own vertical scroll area, so long pages do not move the sidebar or header.
- The collapse/expand control and confidentiality notice are positioned above the logo/navigation. The mobile drawer has a top close control followed by the notice. The sidebar menu can scroll internally only when its available height requires it.
- Existing links, role predicates, labels, icons, and collapsed state are preserved. TypeScript and production build checks passed; desktop/mobile visual UAT remains pending.
- No new endpoint, permission, schema, migration, or data change was introduced. Browser and database reconciliation remain pending.
- Verification: `python -m compileall -q app tests` passed; `npx tsc -b` passed; `npm run build` passed (Vite transformed 2,310 modules); `git diff --check` passed with line-ending notices. Backend tests and browser UAT were not run. `TEST_DATABASE_URL` is unset, and no database was accessed.

## Reusable people/organization and indicator links

- Reused the existing `EntityIndicator` many-to-many relationship. Entity profiles now return associated indicator profiles subject to existing indicator search/reveal permissions; indicator detail pages can associate an existing entity profile using the existing `indicator.create` and `entity.edit` grants.
- Entity profile indicator entry performs the existing exact, type-scoped protected lookup first. It warns when an indicator or matching profile identifiers exist and requires a second explicit action before creating/linking a reusable indicator. Existing matching profile identifiers are associated together on explicit confirmation. No automatic profile merge or finding of wrongdoing is implied.
- Duplicate links return HTTP 409. Entity identifier duplicate errors now direct officers to find and reuse the existing profile. Association changes record an audit event containing profile references and indicator type, never the raw identifier. Indicator values on entity profiles remain masked unless `indicator.reveal` is granted; viewing revealed associated indicators is audited.
- Removed reusable indicator values from the general entity identifier map so entity-sensitive access cannot bypass `indicator.reveal`. No migration, database operation, new permission, role change, or Clari5 behavior was introduced. A synthetic API regression test covers direct/indirect incident relationships, duplicate association rejection, masking, audit, and denied manager access. Python compilation, TypeScript check, production build, and diff check passed. Backend test execution awaits a verified isolated PostgreSQL target; browser walkthrough remains pending.

## Incident registration and detail usability

- Incident Details now identifies an unsubmitted draft and explains who can submit it, presents missing optional values as “Not recorded,” and explains the basis and limits of related-incident links. Audit action codes are displayed with business-readable labels while preserving the same audit records and details.
- Registration already separates required and optional fields, identifies the authenticated registrar, keeps Clari5 Alert ID and branch optional, supports draft/submit actions, and defers optional profile linking until the incident exists. No behavior or permission changes were needed there.
- Updated the UAT plan with officer registration-to-review scenarios and reviewer/manager information review. TypeScript/build/diff checks for this increment pass; browser walkthrough and database-backed workflow execution remain unverified. No API, schema, migration, permission, or data changes were made.

## Historical Excel import empty-cell assessment (implementation pending)

- Inspected `backend/app/services/incident_import.py`, the import endpoints/schemas, incident and financial models, incident edit/detail API, import UI, and synthetic import tests.
- Existing blank cells already accepted: channel, subtype, severity, control gap, and historical Excel registrar. Blank brief descriptions, detection dates, loss, recovery, net loss, category, and status are rejected. Missing currency is accepted only when the officer supplies an explicit currency override. The parser also currently requires every recognized header, even where the cell itself is optional.
- The import commit is atomic and blocks the entire workbook if any row is invalid. Preview shows valid/invalid counts; commit shows only imported count. Imported rows have per-record audit events and retain the original Excel registrar, but import events do not record source/missing field names. Subsequent update audit records changed field names. Details are editable through existing incident permissions.
- Do not replace absent dates or amounts with a guessed date or zero. Supporting blank detection dates requires allowing `incidents.incident_date` to be NULL and propagating that state through incident list/detail schemas, ordering/search, filters, reports, and dashboard date handling. Supporting missing financial values requires nullable `financial_impacts` numeric columns (`attempted_amount`, `successful_amount`, `total_exposure`, `actual_loss`, `recovered_amount`) and nullable-aware formatting/calculations; today those columns are NOT NULL and views present missing amounts as zero.
- Empty category/status references and missing source Incident IDs also need explicit rules. Category is a NOT NULL foreign key and is required by type-based ID generation; status is a NOT NULL system-managed foreign key. Do not invent an “Unknown” category, type code, or status. Preserve supplied legacy IDs; an absent ID can use the existing generator only when an approved fraud type/code is available. Currency can continue to require an explicit row value or officer-provided override.
- Planning direction now approved: import valid rows while reporting rejected rows; keep missing optional text, dates, amounts, branch, Clari5 reference, and currency as NULL/empty without invented values. The label `Imported with no value` is a display cue backed by source-missing provenance, not a stored business value.
- Proposed migration 0007 must relax `incidents.incident_date` and the nullable financial values. Relaxing `brief_description`, `fraud_type_id`, or `status_id` is conditional on management approval because they are currently required business/system fields. This is a proposal only: no migration was created/applied, no source code or application records were changed, and no database was accessed. Existing values receive no backfill.
- Importable complete/incomplete rows are proposed to commit together in one transaction while invalid rows are reported separately; a persistence failure rolls back the importable set. Reuse audit JSON and existing idempotency columns for batch, source row, importer, and retry provenance; do not store raw workbook rows in audit logs.

## Historical Excel import improvement plan

- Added `IMPORT_DECISION_PAPER.md` with proposed 0007 nullability changes, nullable-aware API/report handling, partial-row processing, ID retry strategy, batch/row audit provenance, user-interface treatment, and UAT/verification gates.
- Proposal reuses existing audit JSON and idempotency columns; it adds no table. Proposed DB relaxation covers `incidents.incident_date`, `fraud_type_id`, and `status_id`, plus `financial_impacts.currency` and all five numeric amount columns. Existing data receives no backfill or update. Revision 0007 is not created/applied.
- Importable rows with blank original Incident ID can use the current `WEG-{type-code}-{sequence}` allocator only where an approved fraud type code exists. If the source ID and type code are both absent, no compliant generated ID is possible under the approved pattern; row handling awaits owner decision.
- Business/records-owner decisions remain required for allowing missing required description/type/category/status as incomplete rows; who may initially supply missing type/category/status; handling a source net-loss value without its loss/recovery components; and retaining a workbook digest in audit metadata. A row with neither a source Incident ID nor a configured approved type code cannot receive the standard generated ID and is proposed for rejection.
- Verification for this planning increment: `git diff --check` passed. Python, TypeScript, build, backend tests, API/runtime behavior, migration, and browser workflow were not run. No database operation was performed.
