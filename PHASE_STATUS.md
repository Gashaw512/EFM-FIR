# EFM-FIR Status

## EFM Intelligence Increment 5 stabilization (2026-11-27)

- Added a distinct typed execution lifecycle to intelligence responses: planner status, response outcome, execution method, explanation status, and explicit model/fallback booleans. Provider configuration/availability no longer implies that the model contributed to a particular answer. Rejected model plans remain classified as rejected even when the deterministic fallback produces a supported answer.
- Local Ollama inference now uses the same fixed **2 GiB available-memory preflight** as the evaluation harness. If the operating system cannot verify memory or the threshold is not met, inference is blocked and System Status reports deterministic fallback; no threshold was lowered. This matches the current Windows result and avoids retrying a model on an under-resourced host.
- Expanded provider/orchestrator contract tests and corrected the evaluation harness to report model proposal correctness separately from backend validation and deterministic execution. Its scope explicitly excludes final user-facing API-answer evaluation.
- Safe non-database backend unit suite: **88 passed, 0 failed**, one upstream Starlette/httpx deprecation warning. Python compilation and TypeScript/Vite production build passed. Ollama/model presence was reachable in the initial preflight. Subsequent memory checks measured **0.75 GiB**, then **0.69 GiB** available against the 2.0 GiB minimum. The final harness stopped at memory preflight; no inference was attempted.
- Authenticated browser journey, real account permissions, PostgreSQL integration, and conversational end-to-end runtime remain unverified. No database, migration, role, permission, production setting, live source, Clari5, commit, push, or deployment was changed. Overall MVP acceptance is **blocked by infrastructure and browser/test-account availability**, not passed. See `docs/efm-intelligence-agent/INCREMENT_5_ACCEPTANCE_REPORT.md`.

## EFM Intelligence Increment 4 (2026-11-27)

- Consolidated the synthetic Intelligence navigation labels so the assistant is primary and fixture-only tools are explicitly marked as demos. Added contextual links to authoritative Historical Intelligence, Incident Registry, and Reports & Analytics routes; operational registries and APIs remain unchanged.
- The `/api/intelligence-demo/query` response now has a typed outer response contract for the verified answer, period, source, calculations, citations, operation evidence, and execution/fallback metadata. Null optional fields are omitted to preserve the existing response shape. Metadata distinguishes actual accepted model contribution, deterministic fallback, no-model product information, and model clarification.
- The assistant request allows a bounded 185-second client timeout to accommodate the existing local planner-plus-summary workflow; a request remains single-flight, and the question remains available to retry after an error. The page labels model readiness separately from whether a model contributed to the particular answer.
- Focused backend suite: **71 passed, 0 failed**, one Starlette/httpx deprecation warning. Frontend `npm run build` (`tsc -b` plus Vite production build): passed after sandbox `spawn EPERM` was retried with approved elevated process execution. No browser walkthrough, PostgreSQL connection, or live Ollama inference was run in this increment; live-model evaluation remains blocked by the recorded memory preflight.
- No database schema/migrations, permissions, roles, production data, Clari5, external AI services, deployments, commits, or pushes were changed. See `docs/efm-intelligence-agent/INCREMENT_4_IMPLEMENTATION_REPORT.md` for the capability ownership map and remaining limitations.

## EFM Intelligence Phase 1 semantic-planning continuation (2026-11-27)

- Evolved the synthetic semantic registry into separate metric, dimension, terminology, and capability definitions, including aliases, calculation meaning, source/evidence, supported filters, existing permissions, reporting-period and currency behavior, operating profile, limitations, and unavailable measures. Calculations remain in deterministic services.
- Local planner now receives only permission-filtered semantics and fixture choices. It must provide objective type, selected metric identifiers, and operation-level supporting text grounded in the current question or validated previous user question. Backend validation checks capability/permission, metric consistency, filters and values, reporting periods, explicit date support, context retention/replacement, operation bounds, shared scope, and unavailable measures before any calculation.
- Kept financial loss, amount involved, recovery, and outstanding loss distinct. Only recorded synthetic financial loss is available and remains Decimal-summed by original currency; other fields are explicitly unavailable. Generic exposure does not silently route to loss.
- Added 23 synthetic semantic-planning evaluation cases and a loopback-only Ollama harness. It detected installed `qwen3.5:0.8b` but stopped before inference because available memory was 0.62 GiB (<2 GiB minimum). Actual model accuracy/latency was not measured.
- Fixed the named current/previous-quarter fallback output and preserved its 12 source references and compatibility facts. The deterministic fallback now classifies through the semantic capability aliases and asks to split multi-capability requests rather than returning a partial result. Safe focused suite: **71 passed, 0 failed**, one upstream Starlette/httpx deprecation warning. Python compilation and `git diff --check` passed for the changed backend slice. No frontend source changed, PostgreSQL was not connected, and no migrations, permissions, production data, Clari5, or deployment were changed.
- Phase 1 remains **partial** pending safe actual-model evaluation, authenticated browser/context journey, and business confirmation of the business timezone and metric definitions. This is not Phase 1 completion certification.

## EFM Intelligence master product assessment and semantic registry (2026-11-27)

- Phase 0 source review is recorded in `docs/efm-intelligence-agent/MASTER_PRODUCT_EVOLUTION_ASSESSMENT.md`. It verifies the synthetic-only assistant, existing five-role/RBAC boundary, process-local incident-bound coordination demo, and absence of document ingestion, durable employee coordination, model registry/training, and live EFM retrieval.
- Added a controlled synthetic business-semantic catalog for metrics, dimensions, definitions, calculation methods, source, aliases, and limitations. The model receives only semantics covered by the user's existing capability permissions.
- Suggested assistant questions are generated from that same permission-filtered capability catalog; a duplicate global list was removed from demo JSON.
- Financial loss is explicitly distinct from amount involved, recovered amount, and outstanding balance. Currency remains grouped and unconverted.
- Verification: focused safe intelligence API suite **65 passed, 0 failed**, with one upstream Starlette/httpx deprecation warning. Python compilation and `git diff --check` are verified for this slice. No frontend source changed in this slice; no database integration or frontend browser journey was run. No schema, migration, permission, role, production source, Clari5, or deployment changes.
- Proposed Phase 2 durable coordination and Phase 3 knowledge ingestion remain gated on bank workflow/security approvals and an independently verified disposable PostgreSQL target.

## EFM Intelligence Increment 3 (2026-11-27)

- P0 workspace refinement: assistant is now the default experience; navigation is reduced to Intelligence, Historical Analysis, Department Coordination, and Reports & Briefings. The synthetic report importer remains under Reports & Briefings. Technical profile/capability catalogue detail is no longer foregrounded; the synthetic-data disclosure, model/fallback state, evidence, and runtime security gate remain.
- P1 orchestration: validated contextual plans can include up to six unique approved analytical operations. Server-side permission/cue/scope checks precede bounded Python execution. Each result includes operation-specific facts, reporting period, calculation, source, and permission-filtered citations. Relative period windows are resolved deterministically by Python and checked against model-proposed dates.
- Verification: focused safe backend/API suite **63 passed**, one upstream deprecation warning; Python compilation passed; frontend TypeScript and production build passed after an initial TypeScript target compatibility fix (Vite/esbuild required approved process-spawn execution after sandbox `EPERM`); final `git diff --check` passed with line-ending notices only. No PostgreSQL integration, migration, full backend suite, authenticated browser, responsive-browser or live Ollama evaluation was performed.
- No schema, permissions, deployment config, production data, Clari5, external AI service or deployment changes. Admin settings/model lifecycle and durable department-scoped coordination remain unimplemented. See `docs/efm-intelligence-agent/INCREMENT_3_IMPLEMENTATION_STATUS.md`.

## Current product scope

EFM-FIR is a standalone manual incident registry and historical information service for the Enterprise Fraud Management Division. Clari5 remains the bank's separate monitoring and investigation platform. EFM-FIR does not monitor or block transactions.

Implemented modules include authentication and user administration, incident registration/review, historical XLSX/CSV import, incident search and details, dashboard, incident CSV reports, reference data, audit trail, entity and victim profiles, and historical indicator lookup.

## Administrator system health diagnostics (2026-11-26)

- Implemented backend-only execution of a fixed Linux diagnostics script through `/usr/bin/sudo -n` and the exact configured script path; the API accepts no executable or command input.
- Added explicit `system.health.manage`, assigned only to the existing System Administrator role. Frontend page/navigation and all four API endpoints enforce it independently.
- Added persistent report snapshots, actor attribution, audit events, 90-day retention, pagination, bounded/filterable log views and process/database advisory locking plus a one-minute run interval.
- Added read-only checks for EFM-FIR service candidates, Nginx/PostgreSQL services, API/readiness/proxy/frontend endpoints, CPU/load/memory/filesystem/inodes/uptime, listeners, release/configuration paths and dedicated EFM-FIR logs. Unix-socket PostgreSQL is not treated as a missing-TCP failure.
- Added `backend/scripts/efm_fir_diagnostics.py` and deployment guidance in `SYSTEM_HEALTH_DIAGNOSTICS.md`. Shared Nginx logs are intentionally not exposed; dedicated EFM-FIR log files must be configured and approved on the host.
- Added forward-only Alembic revision `0008_system_health_diagnostics.py`. No migration was applied to UAT and no deployment-server changes were made.
- Verification completed: full backend suite passed (**133 passed, 1 existing Starlette/httpx deprecation warning**) against an isolated PostgreSQL 18 test database; migration-specific/RBAC/system-health subset passed before the final Unix-socket assertion was included, and the full rerun includes it. Python compileall, Alembic history/head (`0008`), and frontend TypeScript/production build passed. Ubuntu script syntax/JSON behavior was exercised under WSL using synthetic/mocked checks; no deployed services or logs were queried. Fresh `0001→0008`, `0004→0008`, schema comparison, and runtime-role health checks passed on disposable PostgreSQL 18. PostgreSQL 16 and the actual UAT host, sudoers rule, dedicated Nginx log configuration, and deployed API/browser workflow remain unverified.

## Reference code input compatibility

Reference Data now accepts business-facing fraud type codes such as `WEG-SC` and retains the existing stored suffix (`SC`) consumed by the allocator. This preserves the current schema and ID format while preventing `WEG-WEG-SC-001`. Frontend and API validation accept the prefixed or legacy suffix input; malformed codes remain rejected and canonical duplicates are blocked. Synthetic regression coverage was added. API runtime tests and browser UAT remain pending isolated PostgreSQL availability; no migration or database was used for this change.

## Role and access control assessment

Created `ROLE_ACCESS_CONTROL_ASSESSMENT.md`, `ROLE_ACCESS_CONTROL_DESIGN.md`, and `ROLE_ACCESS_CONTROL_IMPLEMENTATION_PLAN.md` from current source. Confirmed that role grants are additive, multi-role assignments are supported, incident editing is not scoped to owner/assignment/branch/status, and review endpoints do not independently prevent a reviewer from acting on their own incident when role combinations grant review. Five existing role templates remain unchanged. No live role inventory or database query was performed. All proposed RBAC/workflow changes await EFM, IAM, Information Security, Records Management and, where relevant, Internal Audit approval; API regression and named-role UAT are pending.

## Historical import financial parsing correction

The financial parser now returns a fixed typed representation for loss, recovered amount, source net loss, currency, and parse errors. Invalid nonblank numbers remain row-level validation errors and no longer leave a key absent before reconciliation. Blank amounts remain NULL; zero remains Decimal zero. Grouped comma numbers and explicit three-letter currency codes in amount cells are parsed, and embedded codes must agree with the currency column/override. Ambiguous currency symbols such as `$` are rejected rather than guessed. Supplied Net Loss is checked against the existing approved rule (loss less recovery); the stored net remains derived. Regression API cases were added for CSV/XLSX, omitted/blank/zero fields, alternative headers, manual mapping, formatted values, bad values, currency override/mismatch, and reconciliation. Python compilation and direct parser checks passed. API tests were not run because the test fixture drops/recreates `public` and an isolated PostgreSQL target was not verified; no database or migration was used. Therefore the preview endpoint is not yet runtime-verified after this fix.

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

## Historical Excel incident import implementation

- Import accepts complete and incomplete storable rows alongside rejected rows. Results include original worksheet row numbers, row outcome, missing fields, and rejection reasons. Absent source values remain NULL; the importer does not invent dates, amounts, branches, Clari5 references, descriptions, or reference values.
- The authenticated importer is retained separately from the historical registrar. Audit metadata records batch/source-row provenance and missing field names without copying raw workbook data. Deterministic request keys protect exact retries; duplicate supplied incident references are rejected, never overwritten.
- Migration `0007_nullable_historical_import_values.py` was created to permit missing date, type/category, workflow status, description, and financial values. It contains no backfill and adds no tables. It is script head but has **not** been applied. Migrations 0001–0006 and operational records were not changed.
- Incomplete records display `Imported with no value` only for source-missing text supported by provenance. Authorized users can complete them through normal editing. Submission revalidates mandatory information, so incomplete imports cannot bypass lifecycle controls. Source workflow status is retained in provenance and is not silently applied.
- Incident lists/details, reports, dashboard and historical exposure handling were made NULL-aware. Unknown amounts are not shown or aggregated as zero; currency totals remain separate. No permission or role changes were made.
- Synthetic regression tests were added for complete imports, missing data, mixed valid/invalid rows, duplicate source records, provenance/audit, and post-import editing/submission. They were not run: a read-only connection to the isolated test target `localhost:54329/efm_fir_test` failed with an OperationalError. No application database was accessed and no migration was applied.
- Import preview now detects common alternate headings, reports ambiguous matches, and returns mapped source values for the first 25 rows. Officers can map columns to incident fields, leave source fields unmapped, and must explicitly confirm before populated unmapped columns are excluded. Duplicate destination mappings are rejected. Per-user browser templates retain header-to-field rules only; they do not store workbook values or synchronize across devices. Commit requires a fingerprint binding it to the previewed file, mappings, currency override, and current validation/reference resolutions. Audit events record source header-to-field choices but no cell values. Preview and import provide downloadable row-level CSV summaries, and the Incident Registry can filter incomplete imported records. Regression tests cover aliases, mapped preview, manual mapping, preview consistency, duplicates, partial rows, audit, and incomplete filtering/editing; they are not yet database-tested.
- Verified checks: Python compilation, TypeScript check, frontend production build, and diff check passed. Not verified at runtime: migration upgrade, backend suite, actual import API, browser workflow, or operational DB preservation. Repeat database checks only after verifying an isolated PostgreSQL target, then run synthetic browser UAT.

## Incomplete-import registry filter SQL regression (2026-11-23)

- The incomplete-import list query contained a correlated financial-completeness `EXISTS` while the registry projection also outer-joined `FinancialImpact`. SQLAlchemy could auto-correlate the inner table away in the composed row query, causing the filtered request to fail while the ordinary list remained valid.
- The subquery now explicitly correlates only to `Incident`, retaining `FinancialImpact` as its own FROM source. This preserves incomplete classification and does not change import, status, permission, or data rules.
- Added an API regression scenario for imported incomplete rows combined with status filtering, sorting, and pagination, plus ordinary status-filtered listing. The case is added but not runtime-executed because isolated PostgreSQL at `localhost:54329` is unreachable; neither the development/UAT database nor the application database was accessed.

## Victim registration protection configuration (2026-11-23)

- The victim-create 503 is returned when field encryption or HMAC lookup key material is absent/too short. The operation fails closed before commit; encryption/HMAC is not bypassed.
- Backend `.env` resolution is now anchored to the backend source location rather than the Uvicorn working directory. The 503 remains generic to clients; server logs now name only the unavailable protection setting, never secret material or request content. The UI gives an actionable system-administrator message.
- Added a synthetic API regression test for missing-key failure/no persistence. Runtime test execution is pending an isolated PostgreSQL service; no `.env` values were read or changed. Setup guidance now explains independently generated keys and restart requirements.
- Read-only configuration audit found the active HMAC and field-encryption values are both shorter than the 32-byte minimum. The configured database contains zero victim rows and zero HMAC-indexed victim, entity-identifier, or historical-indicator rows; no key was replaced and no records were modified.
- Added startup validation that rejects missing, short, and documented placeholder keys while reporting variable names only. A synthetic executable check confirmed the startup error contains no key values. Existing-key continuity remains operationally critical: a different HMAC key changes all exact-match digests; a different encryption key prevents decryption of old ciphertext.
- Python compilation, TypeScript check, synthetic key validation/HMAC checks, configured-startup diagnostic, and diff check passed. Database-backed automated tests were not run because the isolated test PostgreSQL service is unavailable. A production frontend build passed earlier in this work sequence; the final repeat build approval was rejected and no frontend source changed in this key-validation increment.

## Incident detail import-provenance regression

- Root cause: `_detail()` expanded `IncidentListItem.model_dump()` into `IncidentDetail`, then supplied `imported_from_excel` and the other import fields again as explicit keywords. Python rejected the duplicate keyword.
- Full-scope detail now builds the shared projection using the existing `INCIDENT_IMPORTED` audit metadata, then adds detail-only fields once. Oversight remains on its existing redacted projection. No records, audit events, permissions, or schema were changed.
- Added regression assertions for imported provenance, manual detail defaults, and manually registered records with absent optional fields. Python compilation, TypeScript check, production build, and diff validation pass. Database-backed tests were not run because a read-only connection to `localhost:54329/efm_fir_test` failed. Migration 0007 remains unapplied.

## Victim information access review (2026-11-23)

- Source review confirms Manager receives masked victim data (`victim.view`, `victim.review`); Officer can create and exact-search but has no sensitive reveal permission; Supervisor has `victim.sensitive.view`; System Administrator and Read-Only have no victim access. The `[restricted]` values shown to Manager/Officer are expected under current grants.
- Victim routes do not currently enforce creator, assigned-incident, or branch scope. Victim creator/branch and incident registrar/assignee/branch fields exist, but user branch membership and a consistent resource policy do not. Do not describe current access as assignment-scoped.
- Added value-free per-record audit events for sensitive exact-search results, directory rows, and victim details revealed through incident details. No permission grants, roles, database records, schema, or migrations changed.
- Added regression assertions for current masked/denied API behavior and sensitive-view audit references. Python compilation passed. Tests were not executed because `backend/tests/conftest.py` drops/recreates `public` and no safe, reachable isolated test PostgreSQL target was verified. Frontend source was unchanged; TypeScript check and production build passed. `git diff --check` passed (line-ending warnings only).
- Target access design and required EFM/IAM/Information Security/Privacy/Records/Internal Audit decisions are documented in the role access documents and Decision 7 of `BUSINESS_DECISIONS_FOR_ACCEPTANCE.md`. No business-policy-dependent permission change is active.

## Victim detail NULL-financial resilience (2026-11-23)

- The provided traceback excerpt ended before the exception and application frame, so its exact runtime exception could not be confirmed. Source inspection found a concrete HTTP 500 path: `_link_items()` formatted nullable imported `FinancialImpact.total_exposure` as a decimal string. It also treated missing loss/recovery as zero, which could misstate historical values.
- Victim incident-link response fields are now nullable; the service preserves missing exposure/loss/recovery as NULL and calculates net loss only when both loss and recovery exist. The victim profile displays NULL amounts as “Not recorded.” No source data is changed and no migration is required.
- Added a synthetic API regression for a victim linked to an incident with NULL financial fields. Python compilation, frontend TypeScript check/production build, and `git diff --check` passed. The database-backed regression was not run because the test fixture drops/recreates its target schema and a verified isolated PostgreSQL target was not available.

## Historical workbook import feedback (2026-11-23)

- Reviewed the supplied tab-separated workbook extract and importer validation. Existing incident references and exact previously imported source rows are correctly protected from duplicate insertion; do not re-import those IDs as new records.
- Import reference matching now accepts a punctuation-only variation when it uniquely resolves to an existing approved category, subtype, status, or branch. It reports normalized collisions as ambiguous and never creates or guesses a reference. Added a synthetic import-preview regression for category/status hyphen variants.
- Different/typo-like labels such as `Unauthorized Cross-Currenc Txn`, `ATM Card Mislinkage`, and `Escalated To Incident Owner` remain unresolved pending owner-approved mapping. Non-numeric recovery comments and values with unverified precision remain invalid; no amounts or statuses are inferred.
- Python compilation and frontend build/typecheck plus diff validation are verified below; database-backed import tests are not run because the test fixture destructively rebuilds `public` and an isolated target was not verified. The attached material is a text extract, so the underlying Excel numeric precision/cell formatting could not be inspected.

## Incident workspace and historical identifier navigation (2026-11-25)

- The current data model deliberately separates reusable People & Organizations profiles, victim/customer profiles, and encrypted reusable indicators. Incident relationships are independently recorded; indicators can also relate to entities and victims. These responsibilities should remain distinct because their business meanings, privacy controls, and relationship history differ.
- Incident Details now presents a compact summary and permission-filtered tabs for Overview & finances, People & victims, Identifiers & connections, and History & review. Existing forms, relationship lists, audit links, status controls, and backend permissions remain in place; the summary does not reveal branch, assigned officer, or Clari5 alert reference in oversight scope.
- The Identifiers & Indicators directory and APIs remain available through Historical Intelligence and contextual incident/profile links, but the duplicate top-level sidebar item was removed. Exact cross-record search stays in Historical Intelligence; reusable indicator registration/profile maintenance remains in its contextual directory. No route, permission, API, model, migration, or record changed.
- TypeScript/build and runtime browser/accessibility UAT are pending this increment. Use `INC-DETAIL-NAV-01` through `INC-DETAIL-NAV-04` in UAT for role visibility, tab navigation, relationships, and responsive layouts.

## End-to-end EFM workflow assessment (2026-11-25)

- Added `END_TO_END_BUSINESS_PROCESS_ASSESSMENT.md` with source-verified capability by module, current workflow diagram, current role boundary summary, and priority/approval backlog. Existing application code supports the incident registry, historical relationship lookup, record associations, review statuses, and reporting; it does not implement departmental task coordination as a complete workflow.
- Confirmed that assignment is not operable despite `assigned_officer_id`; investigation-note and evidence tables have no corresponding management APIs/UI; dashboard follow-up is based on note follow-up dates rather than managed tasks. No department directory, assignment/reassignment history, response/return workflow, scheduled overdue escalation, or separate closure approval exists.
- Connected the existing VictimIndicator relationship to Victim Registry detail: authorized profile readers with `indicator.search` now see linked indicator records; values remain masked unless the existing `indicator.reveal` permission applies. Profile access to indicator associations is audited without storing the values. Authorized users with the existing creation/association grants can exact-check and associate a reusable indicator from the victim profile. Added a regression test for masked/revealed display, access audit, and denied profile access.
- No automatic department/employee assignment or overdue escalation was added. Those changes require management approval for departments, roles/scope, due-date policy, notification recipients, review/closure controls, and evidence handling. Existing role grants, business statuses, database structure, and records remain unchanged.
- Current Incident Details/navigation source was TypeScript/build verified before this latest victim-profile source addition. Re-run TypeScript/production build and `git diff --check` after final changes. No backend tests or database tests were run. Browser, keyboard/viewport, named-role, task workflow, and report reconciliation UAT remain pending.

## Indicator workflow usability (2026-11-25)

- Kept the existing indicator registry route and contextual access; did not restore a sidebar destination or change permissions, APIs, models, or database records.
- The registration form now requires a protected, type-specific exact lookup before confirmation. It explains whether an indicator profile already exists, lists authorized incident/profile links, and distinguishes reusing/linking from registering/linking. Backend HMAC deduplication remains authoritative. Successful confirmation opens the indicator history page.
- Reviewed lifecycle support: indicator update/deactivation is not implemented. `HistoricalIndicator` has no active flag and there are no update/deactivation API routes; implementing a safe lifecycle requires an approved retention/deactivation and audit policy.
- Frontend TypeScript/production build passed. Local Vite SPA routes returned HTTP 200 for intelligence and indicator paths; unauthenticated indicator detail/search/create API requests returned HTTP 401. Authenticated create/link/search UI journeys and database-backed tests remain unverified because no authorized test session or verified isolated PostgreSQL database was available. `git diff --check` passed with line-ending conversion warnings only.

## Incident Registry usability refresh (2026-11-25)

- Reorganized the existing registry header and actions; the authorized import flow is now directly reachable from the header and retains its existing preview, mapping, confirmation, and result behavior.
- Kept incident search visible and grouped other filters into date, classification, workflow, source/location, and sorting sections. Filter changes now apply together through an explicit Apply action; active filters are summarized and reset clears values and URL state. Existing API parameters and dashboard query-string filters are preserved.
- Reduced table width by combining category/type, removing redundant recovery/net-loss/channel columns from the list, and keeping incident, detection, classification, severity, description, branch, currency-specific financial loss, status, and registrar visible. Historical incomplete status is shown separately from workflow status, with imported missing fields called out and NULL financial values never formatted as zero.
- Frontend TypeScript and production build passed. `git diff --check` passed with line-ending conversion warnings. No dedicated frontend test script exists; browser verification of filtering, pagination, registration, and import remains pending and is recorded in UAT.

## Alembic migration determinism repair

- Revision `0001` is now frozen PostgreSQL DDL from its original source baseline. It no longer imports current ORM metadata, preventing later model changes from appearing before their migration revisions.
- Revision `0005` now owns fixed DDL for its five new relationship/history tables rather than creating whichever table definitions are in current model classes. Revisions `0002`/`0003` retain guarded compatibility behavior; `0002` downgrade is now a no-op because its objects are in the original `0001` baseline.
- Fixed `0006` check detection to recognize the constraint name after SQLAlchemy's `ck_%(table_name)s_%(constraint_name)s` naming convention expands already-prefixed fraud-type names. Application model nullability now agrees with `0007` for optional historical fraud type/status references.
- Isolated PostgreSQL 18 migration run succeeded from empty database through `0007`; revision head, 29 application tables, model columns/nullability, PK/unique/check/FK/index names and duplicate constraint names were checked by `test_migration_chain.py`. A synthetic incident and its financial values survived a `0004` → `0007` upgrade. Runtime role grants were applied on a separate disposable database and confirmed to allow ordinary DML/health queries without database or schema CREATE; `/api/health` and `/api/health/db` returned HTTP 200.
- The full backend suite ran on an isolated test database: 109 passed, 9 failed. The failures were existing expectation/fixture mismatches in dashboard response fields, indicator relationship results, incident helpers, fraud code uniqueness and audit search; no migration exception occurred. Targeted migration comparison subsequently passed (1 passed). PostgreSQL 16 on the deployment host and browser workflows remain unverified. No UAT/deployment database was accessed or changed.

## EFM Intelligence Phase E validation (2026-11-26)

- Continued the uncommitted `prototype/efm-intelligence-synthetic` Phase D work; no merge, deployment, migration, production data access, live Clari5 connection, model install, role change, or permission grant occurred.
- Strengthened the process-local synthetic coordination demo with maker-checker enforcement: request creators cannot review, return for clarification, or close their own request. API responses omit internal actor identifiers. Added lifecycle/API regressions.
- Optional Ollama URL handling now rejects credentials, non-root paths, query/fragment and non-loopback destinations, and does not follow redirects. This narrows server-side request exposure but does not replace an isolated runtime/network policy.
- Coordination report preview/export now has a dedicated request/due-date source view, with regression coverage for preview and workbook contents. Financial exposure preview displays exact server-formatted decimal strings without frontend floating-point conversion.
- Added Phase E validation, authenticated testing, coordination persistence, AI evaluation, UI/UX, demonstration, KPI and known-limitation documents under `docs/efm-intelligence-agent/`. Focused tests: 25 passed, 0 failed; backend compilation and frontend TypeScript/Vite production build passed; `git diff --check` passed.
- Authenticated browser demonstration, responsive viewport verification, full database-backed suite and actual application restart check remain unverified. The broader fixture drops/rebuilds PostgreSQL `public`; no independently verified disposable database was available, so it was not run. Ollama and `nvidia-smi` were unavailable; no model evaluation was performed. Coordination remains process-local and resets on restart. No production pilot approval is implied.

## Local synthetic EFM Intelligence demo preparation (2026-11-27)

- Added guarded PowerShell setup/start/stop/preflight scripts and a seed script for two local synthetic accounts reusing existing EFM Supervisor and EFM Manager roles. Demo mode permits only PostgreSQL database `efm_fir_demo` on loopback, rejects remote clients, requires a fresh empty public schema on first setup, generates ignored `.env.demo` secrets, and never reads the repository `.env`. No roles/permissions were changed. Script flow is implemented but not end-to-end executed; no local PostgreSQL service was verified.
- Replaced the prior local summarizer-only design with an optional actual Ollama call carrying the question in synthetic mode. It must return a constrained JSON plan; Pydantic validation and allow-list checks reject unknown fields/dimensions; Python executes calculations over the fixed fixture and returns the real fixture references. A second Ollama response receives only minimized synthetic calculated evidence. Direct DB access, SQL generation, writes, external AI and live Clari5 remain excluded. Model status now checks exact model presence. Ollama requests are loopback-only and redirects are not followed.
- Added centrally loaded synthetic configuration for questions/departments/report labels and setup/user/troubleshooting/customization/actual-AI/final-readiness guides. Financial amounts continue to display as backend-provided exact strings.
- Earlier implementation checks found no Ollama executable on PATH and could not read Windows CIM hardware inventory. A subsequent diagnostic resolved the installed runtime, verified the loopback API/model, and a live synthetic FastAPI query used `qwen3.5:0.8b`; see the verified results below. Local PostgreSQL setup/login, actual React browser journey, full DB-backed suite, and deployment remain unverified.
- See the 27 November 2026 continuation report below for exact current focused-test/build results, live inference observations, and remaining gates.


## Local Ollama verification continuation (27 November 2026)

- Updated the configured default/demo model to `qwen3.5:0.8b`. Preflight now resolves Ollama from common Windows install locations when it is not on PATH, verifies the exact model through `/api/tags`, and confirms the listener is loopback-only using `Get-NetTCPConnection` with `netstat` fallback. The API is reachable at `127.0.0.1:11434`; `netstat` showed that loopback binding. WMI/CIM RAM/GPU inventory remains denied; system hardware is user-reported as Windows 10 Pro, 7.69 GB RAM, Intel UHD 770.
- Actual plan requests use Ollama `think=false` and a JSON schema constrained to approved intent/filter values. An actual small-model response was structurally valid but semantically wrong; semantic validation rejected it. Python resolved explicit January-March and April-June periods and the Digital Banking filter, returning 3 and 1 confirmed synthetic incidents and four matching fixture references. Ollama generated a qualitative explanation from minimized derived findings. Unsupported numbers/source references in generated text are rejected.
- `backend/scripts/verify_local_ai_demo.py` and `verify-ai-demo.ps1` provide repeatable API inference verification. The live route test passed with an injected synthetic auth context and audit sink; it did not connect to PostgreSQL or validate a real JWT login.
- New verification results are recorded in `docs/efm-intelligence-agent/ACTUAL_AI_TEST_RESULTS.md`. Database-backed setup, real React browser login, the full destructive test suite, and production use remain unverified.

## Demo seeding safety correction (27 November 2026)

- Migration revisions 0004, 0005, and 0008 add RBAC catalog/configuration rows; the prior demo seeder incorrectly treated all permissions rows as business data and stopped. The demo-only seeder now permits only `roles`, `permissions`, and `role_permissions` in its initial-baseline check, refuses any other populated application table, and adds missing approved RBAC catalog/grant rows without deleting or rewriting existing authorization records.
- Demo setup and preflight now require `EFM_DEMO_MODE=true` and validate the exact loopback `efm_fir_demo` target before a connection, including first-time setup. Setup restores process environment values on exit rather than leaving the demo database URL and generated keys in the caller's shell.
- Database-free seed safety tests: **38 passed, 0 failed** across seed and intelligence unit suites; one upstream Starlette/httpx deprecation warning. Python compilation and parsing of all six PowerShell scripts passed.
- No database setup, migration, seeding, login, or browser test was performed in this continuation. A prior read-only inspection command in this session mistakenly inherited the backend `.env` instead of `.env.demo`; it queried only aggregate row counts and role/user names from local `efm_fir`, made no writes, and did not inspect incident contents. No further database access was performed. Treat local demo database identity as unverified until the stricter setup guard accepts it.
- Follow-up correction: strict `.env.demo` preflight now verified the local loopback `efm_fir_demo` target without connecting. The guarded seeder then created `demo.supervisor` and `demo.manager`; a second real seeder run confirmed idempotency without changing their accounts. A TestClient login attempt returned HTTP 403 because its synthetic client address is rejected by the loopback middleware; this did not establish a credential failure. Full browser/JWT verification remains pending because port 8000 is owned by a global Python process and port 5173 by a Node process listening on `0.0.0.0`; neither was stopped or used for login.

## Demo backend reuse and lifecycle hardening (27 November 2026)

- `start-demo.ps1` now reuses port 8000 only when netstat identifies exactly one `127.0.0.1` listener, the PID executable is the repository's backend virtualenv Python, the command line is the expected Uvicorn `app.main:app` command/port, OpenAPI identifies EFM-FIR, liveness and DB readiness pass, and the synthetic-demo middleware boundary is active. The middleware check runs before DB readiness so a non-demo process is never probed against its database.
- State records whether the backend was started by this run. `stop-demo.ps1` leaves reused backends running; owned processes must still match recorded executable and Uvicorn/Vite command identity before stop. The AI memory preflight remains enabled.
- The current port-8000 listener was inspected and is bound to `127.0.0.1`, but its executable is the system Python rather than `backend/.venv`; its protected API probe returned 401 rather than the synthetic-mode 403. Startup correctly refused reuse and did not stop it. Port 5173 is a Node listener bound to `0.0.0.0`; it is not reused or stopped. Browser startup is therefore still blocked by these unverified listeners.
- `scripts/tests/test-demo-lifecycle.ps1`: **3 checks passed**—duplicate start preserves state, shutdown preserves the unmanaged/reused backend, and shutdown refuses an unverified frontend process. Reuse predicate positive and wildcard-negative cases passed with mocked process/API evidence. Direct `start-demo.ps1 -NoBrowser` correctly refused the current port-8000 owner without starting or stopping processes.
- PowerShell syntax, Python compilation, focused backend suite (**38 passed, 0 failed**, one Starlette/httpx warning), and `git diff --check` passed. The lifecycle test made no DB connection. No migration, production config, or non-demo database was changed.

## Context-aware assistant increment (27 November 2026)

- Current request flow remains synthetic-only. A question that the compact model cannot safely turn into an allow-listed plan now results in clarification instead of a generic incident count. Product-definition questions use a clearly sourced fixed EFM-FIR description; they are not labeled AI-generated.
- Added user-scoped, process-local conversations with a 30-minute idle expiry, a six-turn bound, a 200-conversation process cap, explicit reset API, and browser-session history. Follow-up context is sent only for explicit follow-up wording and contains the preceding question plus verified answer; it is treated as untrusted context. It is not database evidence and is not persisted.
- The local model may produce a constrained clarification intent. It cannot calculate or access new data through conversation context; validated plans still run through the Python fixture analytics. When local AI is unavailable, follow-ups ask to be restated fully.
- The EFM Intelligence page now shows recent turns, current question, **New conversation**, and current model status rather than a static disabled-by-default note.
- Focused synthetic unit/API tests: **45 passed, 0 failed** with the destructive root database fixture excluded; Python compilation passed; frontend TypeScript and production build passed after the restricted esbuild spawn failed once; `git diff --check` passed with line-ending warnings only. No live Ollama contextual-follow-up test was run because available RAM is below the configured preflight minimum. No database connection or migration was used.

## Platform foundation baseline audit (27 November 2026)

- Created `feature/efm-intelligence-platform-foundation` from the requested baseline commit `aca15bbb341e819d93f7587d00d1afe20a7da6b4`. The source-only audit confirms that EFM Intelligence remains a synthetic fixture demonstration: no live EFM database retrieval, durable conversations/coordination, institutional knowledge retrieval, provider abstraction, or administrator configuration/versioning is implemented.
- The audit records source evidence, documentation drift, the unresolved Clari5 scope conflict with `AGENTS.md`, recommended incremental foundation work, and business/security decisions in [`PLATFORM_FOUNDATION_BASELINE.md`](docs/efm-intelligence-agent/PLATFORM_FOUNDATION_BASELINE.md). No application code, schema, permissions, database, deployment, or model files changed. No tests or runtime checks were run in this audit.

## MVP1 runtime-control and startup stabilization (27 November 2026)

- Added an existing-permission (`system.health.manage`) server-side AI runtime control for the isolated synthetic profile. It separates requested state from effective availability, persists a shared worker-readable state file, audits accepted setting changes, and rejects enable requests unless memory is known and at least 2 GiB is available and local loopback Ollama/model checks pass. The inference guard still checks memory on each actual call. No role, permission, or migration changed.
- Intelligence now exposes a System Administrator-only control and the backend-reported states. Demo startup continues if AI is blocked/unavailable, preserving EFM-FIR's supported deterministic fallback. Demo scripts restore their PowerShell process environment and report a safe profile/database/runtime summary. No database was connected to.
- Verification on 27 November: safe `tests/unit` suite **97 passed, 0 failed** (one upstream deprecation warning); changed Python modules compiled; TypeScript and Vite production build passed; six PowerShell scripts parsed; demo config-selection/environment-restoration check passed without a PostgreSQL connection. Browser/authenticated UI, live Ollama/model, and database-backed startup/login remain unverified. See [`MVP1 Final Acceptance and UAT Report`](docs/efm-intelligence-agent/MVP1_FINAL_ACCEPTANCE_AND_UAT_REPORT.md).
- UAT deployment was not performed: current host/database identity, change approval, verified backup, release slot, and rollback readiness were unavailable. Local `efm_fir_ap` was neither connected to nor modified; `efm_fir_demo` was not connected to or modified. MVP1 is not yet accepted for UAT deployment.

## Typed conversational context and orchestration (27 November 2026)

- Added a typed Pydantic conversation context and a dedicated synthetic query orchestrator. Context is authenticated-user scoped, bounded, process-local, expires after 30 minutes idle, and serializes turns per conversation. No schema or role/permission changes were made.
- The existing query API delegates to the orchestrator. Local-model output is constrained to existing capabilities and validated against allowed filters, current question cues, bounded references, and server-resolved relative periods. Python analytics remain authoritative; rejected/absent model proposals use a labeled deterministic path. Audit records do not retain question or answer text.
- Safe focused backend test command bypassed destructive parent fixture discovery: **55 passed, 0 failed**, one upstream deprecation warning. Tests did not connect to PostgreSQL. A live Ollama follow-up test and authenticated browser session were not run.
- Architecture and developer verification notes: [`ARCHITECTURE.md`](docs/efm-intelligence-agent/ARCHITECTURE.md), [`DEVELOPMENT_AND_TESTING.md`](docs/efm-intelligence-agent/DEVELOPMENT_AND_TESTING.md). Process-local state is not suitable for multi-worker continuity; channels are not currently supported analytics filters.

## Increment 2 initial productization slice (27 November 2026)

- Added an Intelligence overview with server-provided period/source metrics, synthetic coordination counts, permission-filtered capability descriptions, and clearer navigation labels. Existing assistant, analytics, coordination, reports and synthetic report import remain present.
- Added a deployment-derived runtime policy and fail-closed synthetic API gate. Only explicit non-production local demo mode enables the synthetic Intelligence API; `APP_ENV=production` disables it even if demo mode is mistakenly set. No profile toggle is exposed to users.
- Added a typed capability allowlist and server-side Ollama provider boundary. Existing Python analytics remain authoritative. Ollama health exposes only model identifier, short digest and latency; no endpoint/secret is returned. Chat concurrency is bounded to one. Existing JWT/RBAC and role grants are unchanged.
- Focused safe backend suite: **58 passed, 0 failed**, one upstream deprecation warning. Python compilation and frontend TypeScript/production build passed. The build needed elevated execution after sandbox esbuild `spawn EPERM`. No database connection, full suite, live Ollama generation, authenticated browser walk, migrations, or deployment occurred.
- Durable coordination, department scope, admin configuration/versioning, model activation/training, live EFM retrieval, knowledge retrieval and Clari5 integration remain unimplemented. See [`INCREMENT_2_IMPLEMENTATION_STATUS.md`](docs/efm-intelligence-agent/INCREMENT_2_IMPLEMENTATION_STATUS.md) for feature classifications and decisions.

## Increment 0 product architecture audit (2026-11-28)

- Added `docs/efm-intelligence-agent/MASTER_PRODUCT_ARCHITECTURE.md`, a source-grounded architecture and business ownership audit at commit `a43069b7a53a91278846a8f3b71fa9439e168c35` on `feature/efm-intelligence-platform-foundation`.
- Verified current frontend/API ownership, five-role permission boundaries, incident/entity/victim/indicator relationships, status/confirmation workflow, and the distinction between model-backed synthetic Intelligence and production record services. Confirmed in source that coordination is process-local demo state; `assigned_officer_id`, investigation-note and evidence-metadata models do not constitute operational workflows; no department membership, dynamic scenario templates, secure evidence lifecycle, or Knowledge Centre retrieval was found.
- Documented a dependency-ordered target architecture and conceptual coordination/evidence/knowledge models. These are proposals only; no approval, permission expansion, schema change, or implementation is implied.
- Documentation-only increment: no database, deployment, production data, runtime configuration, application behavior, or permissions were changed. No tests/build/migration were run. `git diff --check` was run; it passed after removing a trailing blank line. Browser, database, and UAT runtime remain unverified as recorded in the MVP1 acceptance report.

## Increment 1 secure incident evidence (2026-11-30)

- Added an incident-scoped evidence-object and relationship model in new forward-only migration `0009`; historical `EvidenceMetadata` remains unchanged and no historical keys were interpreted or migrated. Revision source currently reports `0009` as the single head after `0008`; the migration was not applied to any database.
- Added bounded file upload, signature/OOXML checks, server-generated storage keys, SHA-256 integrity checks, duplicate prevention (including a per-incident database uniqueness guard), private quarantine, explicit scanner configuration, clean-only streaming download, cross-incident reference protection, and minimized audit events for upload, scan result, metadata access, download and integrity failure. No scanner auto-discovery or installation is performed. Without `EVIDENCE_SCANNER_PATH`, uploads remain quarantined and cannot be downloaded.
- Added explicit `incident.evidence.view` (Manager, Supervisor, Officer) and `incident.evidence.upload` (Supervisor, Officer) permissions; Administrator oversight and Read-Only receive no evidence access. Every file API additionally checks the owning incident permission; no unrelated grants changed.
- Integrated optional multi-file upload after incident save and an Evidence tab on Incident Details with protected metadata, status, rescan for authorized users, and clean-only download. Failed attachments do not discard the incident and are reported on its detail page.
- Added operator notes in `docs/SECURE_EVIDENCE_MANAGEMENT.md`. Classification, legal hold and retention remain policy decisions. POSIX storage modes are enforced by the service; Windows NTFS ACLs must be configured by operators.
- Verification: focused synthetic evidence suite **16 passed, 0 failed** (one upstream Starlette/httpx deprecation warning; run with approved local execution because sandbox ACLs deny private test-directory creation); Python compilation passed; `git diff --check` passed; Alembic source history/head reports `0009`; frontend TypeScript/production build passed after sandbox `spawn EPERM` required approved local build execution. A broader safe `tests/unit` run reported **80 passed, 33 failed**: 4 evidence tests failed only because sandbox ACLs denied private file creation (the same focused suite passes outside the sandbox); 29 existing Intelligence demo API tests received 404 because the loaded runtime profile has synthetic demo disabled. Their configuration was not weakened. The destructive root PostgreSQL fixture was excluded. No PostgreSQL connection, migration application, browser session, real malware scanner, UAT, or deployment was run.

## Increment 1.1 evidence stabilization and department/scenario management (2026-11-30)

- Corrected synthetic Intelligence API test isolation by enabling the demo profile only in the dedicated test app/settings overrides. Runtime demo access remains fail-closed. Added scanner non-zero/timeout quarantine checks; unscanned and rejected evidence remains unavailable for download.
- Added forward-only revision `0010` after `0009` for manually configured departments, effective-dated user membership/history, fraud scenarios linked to existing fraud type/subtype references, versioned primary/supporting department ownership, and a nullable incident-to-scenario FK. No department, user, scenario, or ownership data is seeded. The migration grants the four narrowly scoped administration permissions to System Administrator only; department membership does not grant application access.
- Added server-authorized organization administration APIs and a permission-filtered Departments & Fraud Scenarios workspace. Incident registration loads category/subtype-specific scenario choices and enforces selection when configured; incident details show scenario and ownership effective on the incident date. Existing and imported incidents without a scenario remain valid. Ownership changes never reassign incidents or alter incident status.
- Corrected case-insensitive department name uniqueness, effective-date filtering, membership overlap checks, ownership overlap validation, inactive-reference edit behavior, and PostgreSQL constraint names found through offline DDL rendering. Added a minimal active-user lookup protected by membership administration permission, avoiding dependency on broad user-management access.
- Verification on this continuation: focused organization/evidence/intelligence tests **128 passed, 0 failed** before the final two organization assertions; broad safe `tests/unit` **133 passed, 0 failed** before those final two assertions. Organization-specific suite after the two assertions: **21 passed, 0 failed**. One upstream Starlette/httpx deprecation warning. TypeScript/Vite production build passed after fixing a JSX grouping error. Python compilation, `git diff --check`, `alembic heads` (single head `0010`), and offline `alembic upgrade 0009:0010 --sql` passed after correcting overlong PostgreSQL constraint names and naming-convention duplication.
- No PostgreSQL database was connected to and revision `0010` was not applied. Migration was verified by offline SQL generation only. Browser/runtime workflows, PostgreSQL upgrade/schema comparison, permission grants in a populated database, and human-approved department/scenario values remain unverified. The destructive root PostgreSQL test fixture was excluded.
- Persistent Increment 3 coordination is not included in this schema change. The existing architecture records coordination role/scope, segregation, retention, and department visibility decisions as pending; those must be approved before operational coordination permissions and a durable workflow are enabled.

## Increment 3 persistent departmental coordination (2026-11-30)

- Added a distinct persistent incident-linked departmental request workflow in forward-only revision `0011`, with assignment history, sequenced responses, independent response reviews, status/event history, overdue filtering, reopen-with-reason, and non-sending escalation drafts. Incident status and confirmation behavior are unchanged. This feature is separate from the process-local synthetic Intelligence coordination demo.
- Added backend endpoints with per-action permission checks and server-side request scoping. Current department membership is required for department inbox visibility and responses; assigned users must remain current members. The role grants are narrowly specified in `0011`: Manager view-all/assign/review/close; Supervisor view-all/create/assign/respond/review/close; Officer scoped view/create/respond; no default grants to Read-Only or System Administrator. These are code defaults, not evidence of bank approval.
- Added a Departmental Requests workspace and sidebar route behind `coordination.request.view`, including incident links, request creation, assignment, response, review, clarification, closure/reopen, and history.
- Initial focused API/auth/schema checks passed **36 tests** before the latest UI and service refinements. Final safe `tests/unit` run: first sandbox attempt **145 passed, 6 failed** because sandbox ACLs blocked private evidence test storage; approved local rerun: **151 passed, 0 failed**, one upstream Starlette/httpx deprecation warning.
- Not yet verified: PostgreSQL migration/schema application, persistent lifecycle against a database, authenticated browser workflow, or permission behavior with real application accounts. Migration `0011` was generated/rendered offline only and was not applied. No database was connected to or modified. Request attachments, reminders/automatic escalation, and persistent coordination reporting remain unimplemented.

## Domain simplification and workflow integration (2026-11-30)

- Corrected the ownership model to use existing `FraudType` directly. Fraud registration no longer asks for or requires a second FraudScenario selector. The existing subtype remains optional detail; ownership lookup is informational and does not automatically assign incidents or alter their access/status.
- Added forward-only migration `0012` after `0011`: it creates FraudType-level dated primary/supporting ownership and copies all legacy scenario ownership rows with source IDs. Overlapping conflicting legacy mappings are preserved and reported for review rather than collapsed. The old scenario tables and nullable incident relation remain intact for historical/data compatibility. Obsolete scenario role grants are revoked; type ownership editing reuses `reference.manage`.
- Integrated type ownership controls into Reference Data → Fraud Incident Types and department/membership administration into its Departments & Membership tab. Removed the separate Departments & Scenarios sidebar item. The prior organization route redirects to the integrated page. Persistent departmental request actions are embedded under an incident's Departmental Requests section, and the existing queue remains available from that context; no second request workflow was created.
- Updated the operator and coordination documentation to reflect the simplified classification model and preserved compatibility approach.
- Verification: safe backend unit suite **160 passed, 0 failed**, with one upstream Starlette/httpx deprecation warning. The first sandbox attempt reported 154 passed and 6 evidence tests blocked by private-directory ACLs; the same full suite passed when rerun with approved local execution. Python compilation and frontend TypeScript check passed; Vite production build passed (2313 modules). `git diff --check` passed. Alembic reports a single head `0012`; offline SQL rendering for `0011 -> 0012` passed.
- These checks did not apply the migration or connect to PostgreSQL. PostgreSQL schema/data migration, authenticated browser workflows, and live role/department scoping remain unverified. Migration `0012` is source-only; review and apply it through the normal approved database migration process.

## Final usability and organizational access model (2026-11-30)

- Added EFM/Department user category metadata to database-backed roles, preserving the five existing EFM role templates, user-role associations, and existing role-permission mappings. User category is derived from active roles; no duplicate `AppUser` category field was added. User Administration now manages users and configurable roles from the existing permission catalogue. New role creation cannot grant system-wide administrative or sensitive permissions; existing sensitive grants on legacy system templates can be retained or removed but not newly added.
- Added forward-only Alembic revision `0013` after `0012`, including the category check constraint and a minimal Department Request Participant template with only request view/respond. It preserves existing rows/links and adds no tables. The revision has not been applied, and no database was queried intentionally as part of implementation.
- Department Users require effective active department membership. Permission resolution hard-limits them to request view/respond, and coordination service visibility enforces active department scope independent of `view_all`. Request projections omit incident database IDs and requester identity; direct incident routes remain inaccessible under the resolved department permission set. Active department membership is rechecked for responses.
- EFM request creation now requires a fraud type and a non-conflicting effective ownership map, and only allows the primary or a configured supporting department. Missing/conflicting ownership fails closed. No automatic assignment, dispatch, incident status change, or confirmation was added.
- Frontend request types now match nullable restricted incident IDs. User Administration clarifies that editing adds a department membership and existing memberships are ended through Reference Data membership administration.
- Focused database-independent backend checks: **58 passed, 0 failed**, one upstream Starlette/httpx deprecation warning. Python compilation passed. Alembic `heads` reports **0013**; history is linear through `0013`; offline SQL rendering of `0012 -> 0013` passed and produced `ck_roles_category_valid`.
- Frontend `npm run build` passed after a sandbox `spawn EPERM` on the first attempt; the approved local rerun compiled TypeScript and built all 2,313 modules. The unstaged `git diff --check` passed. `git diff --cached --check` reports trailing whitespace in the already-staged snapshot of the role assessment status line; the working-tree version is corrected, and the staged snapshot was left untouched to preserve user staging.
- **Safety exception to disclose:** an initial focused pytest invocation accidentally loaded `backend/tests/conftest.py`, whose autouse session fixture attempts to connect to its configured/default PostgreSQL target and drops/recreates `public`. The command stalled during fixture setup and was interrupted. No database target was inspected and whether it reached the destructive SQL could not be independently verified; no further pytest command uses that conftest (`--confcutdir=tests/unit` is used). Treat any database state possibly associated with that test fixture as unverified and inspect through the approved database owner process before use. No migration was intentionally applied.
- No authenticated browser test, live database migration, actual account/permission inventory, or management/IAM/Information Security approval was performed. No commit, push, or deployment was made.
