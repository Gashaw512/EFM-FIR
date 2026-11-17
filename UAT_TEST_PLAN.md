# EFM-FIR UAT Test Plan

## Phase 4 current verification boundary (2026-11-17)

The current Phase 4 code increment adds a report generation timestamp to CSV response headers and download presentation, and links the dashboard repeat-association entry to the shared-record report. Python compilation, TypeScript check, and Vite production build passed; database-backed tests and browser walkthrough were not run. No database was accessed in this phase. Browser walkthrough is not configured; scenarios below remain UAT work unless individually marked otherwise. Never use the configured operational database for test setup.

| ID | Scenario | Expected result | Actual result | Status |
|---|---|---|---|---|
| P4-01 | Export each authorized incident/history report | CSV contains the selected report; response has a UTC generation timestamp; filename and success notice use that timestamp; export remains permission-gated and audited | Source updated; regression assertions added; API test not executed this phase | NOT RUN |
| P4-02 | Open dashboard repeated-association action | Opens Reports & Analytics with shared historical-record report selected; filters remain available | Source updated; browser walkthrough not run | NOT RUN |
| P4-03 | Officer workflow: register, search, open details, navigate linked records | Authorized records appear with neutral association language, and links return to original records | Existing code paths inspected; role-based interactive walkthrough pending | NOT RUN |
| P4-04 | Manager dashboard and report review | Filtered incident counts reconcile; currencies remain separate; report scope and generation time are clear | Database intentionally not accessed; management reconciliation pending | NOT RUN |
| P4-05 | Restricted role direct API attempts and profile masking | Backend denies unauthorized actions and omits restricted values regardless of hidden UI controls | No permission changes; API/browser verification not run this phase | NOT RUN |

Business decisions still open: occurrence date semantics, victim-name search, entity/indicator unlink authority and history, reviewer/owner boundaries, and legacy import mapping. See `IMPLEMENTATION_CHECKLIST.md` and `DATE_MODEL_RECOMMENDATION.md`.

## Phase 5 business acceptance scenarios — synthetic data only

These scenarios are prepared for named UAT accounts and an approved isolated UAT environment. Actual results are **not run** until executed by EFM users; never seed or alter the configured operational database. Use clearly synthetic names, account/phone values, branches, incidents, and cross-links.

| ID | Role / scenario | Expected result | Actual result | Status |
|---|---|---|---|---|
| P5-INC-01 | Officer registers an incident with approved type, required severity/description, no branch, and no Clari5 alert ID | Save succeeds; generated ID is permanent; empty optional references display as Not specified; backend records authenticated registrar | Not run | NOT RUN |
| P5-INC-02 | Officer registers an incident with a manually supplied Clari5 EFM Alert ID and responsible branch | Both values are retained and searchable; no Clari5 connection is attempted | Not run | NOT RUN |
| P5-REL-01 | Link an existing synthetic victim and a new victim where permitted | Link is explicit; profile PII follows role masking; the same incident loss is not duplicated in victim totals | Not run | NOT RUN |
| P5-REL-02 | Search, link and inspect an existing person/organization | Profile lists recorded related incidents and neutral association state; no guilt conclusion is shown | Not run | NOT RUN |
| P5-REL-03 | Register/link a repeated synthetic indicator and exact-search it | Exact type-specific match returns visible associated incident IDs, direct/indirect relationship source and masked value as authorized | Not run | NOT RUN |
| P5-SEARCH-01 | Search by incident ID, Clari5 reference, type/subtype, branch, date and status; change criteria after obtaining results | Results paginate and open original records; stale results clear when criteria change; empty results explain no match | Source change clears results and resets page; TypeScript check and production build passed; browser behavior not run | NOT RUN |
| P5-SEARCH-02 | Search a protected indicator as allowed and disallowed roles using exact value | Authorized role receives only permitted masked historical associations; unauthorized request is rejected by backend | Not run | NOT RUN |
| P5-DASH-01 | Supervisor/manager applies the same date/type/status/branch filters and reconciles totals to synthetic records | KPI counts reconcile; missing branch remains visible; currencies are separate; recovery rate is computed per currency | Not run | NOT RUN |
| P5-RPT-01 | Authorized manager generates incident and historical relationship CSV reports | Filters match report scope; generated timestamp is present; exports are audited; masked/restricted fields remain omitted | Source/static build only; database/API export verification not run | NOT RUN |
| P5-REF-01 | Authorized administrator reviews active/inactive type, subtype and branch values | Active values are offered for new registration; inactive values remain visible for history and cannot damage incident references | Not run | NOT RUN |
| P5-RBAC-01 | Officer, supervisor, manager, administrator and read-only users attempt permitted and prohibited actions through UI and direct API calls | Backend controls are authoritative; UI visibility agrees; no role receives a new permission | Not run | NOT RUN |
| P5-AUD-01 | Create/update/link/review/export synthetic records and review audit entries | Actor/time/action/reference are visible where authorized; sensitive identifier plaintext is absent | Not run | NOT RUN |
| P5-IMPORT-01 | Preview sanitized historical workbook with valid, duplicate, malformed, and incomplete rows | Row errors are actionable; existing incidents are not overwritten; import follows approved mapping and records importer; no made-up values | Pending records-owner mapping approval; not run | PENDING DECISION |

Business decisions required before the dependent scenarios can pass: `BUSINESS_DECISIONS_FOR_ACCEPTANCE.md` items 1–5.

### Phase 5.3 end-to-end workflow validation

| ID | Scenario | Expected result | Actual result | Status |
|---|---|---|---|---|
| P5.3-LIFE-01 | Officer creates synthetic draft, reopens and edits it, then submits; reviewer advances through only an approved existing transition; officer searches by generated ID | ID remains unchanged; authenticated registrar user ID is returned; only that user sees the Submit action; backend rejects another user; status and audit histories show actor, time and reason | API response now includes registrar user ID and UI compares IDs; Python/TS/build verification pending; DB workflow not executed | NOT RUN |
| P5.3-REL-01 | From Incident Details open each linked victim/entity/indicator and a related incident; from each profile return to incident | Links open the original authorized record; masking remains role-specific; direct/indirect association source is clear and neutral | Source routes inspected; browser walkthrough not run | NOT RUN |
| P5.3-RPT-01 | Generate incident, grouped financial, monthly recovery, and historical association exports with and without filters | Export rows match detection-date/reference/status/channel/severity/branch/currency filters; numeric totals match approved source records per currency; CSV fields are masked and generated time is UTC | Query/frontend parameter mappings inspected; no DB-backed execution or CSV file reconciliation performed | NOT RUN |
| P5.3-DASH-01 | Reconcile summary, status/type/branch charts, currency totals, recovery trend, and repeated associations to the same approved synthetic incident set | Each incident is counted once per applicable grouping; no currencies are combined; repeated association counts match recorded links | Query definitions inspected; database intentionally not accessed; reconciliation not performed | NOT RUN |
| P5.3-REF-01 | Deactivate and rename a reference used by a historical incident; register using active references | Existing incident retains its foreign-key relationship and historical ID; inactive value is excluded from new registration but remains displayed in history; type code uniqueness remains enforced | Source behavior inspected; API/database scenario not executed | NOT RUN |
| P5.3-RBAC-01 | Attempt submit, review, export and sensitive profile access using officer, supervisor, manager, administrator and read-only users | Backend permission denial applies to direct requests; export data and profile fields remain scoped; no permissions are expanded | Existing API permissions inspected; full endpoint matrix not run in this increment | NOT RUN |

### Dashboard drill-down

| ID | Scenario | Expected result | Actual result | Status |
|---|---|---|---|---|
| P5.4-DASH-01 | Apply dashboard filters, then open Registered, Submitted, Under Review, Pending Approval, Closed, Rejected, or Under Investigation counts | Incident Registry opens with the corresponding status and the dashboard's date/category/type/channel/severity/branch filters preselected and applied | URL handoff implemented; Python compile, TypeScript and production build passed; browser/data behavior not run | NOT RUN |

### Phase 5.2 workflow refinements

Verification note: Python compilation, TypeScript checking, and the production build passed. Backend tests and browser tests were not run. `TEST_DATABASE_URL` is unset; no database was accessed. The frontend has no automated test script.

| ID | Scenario | Expected result | Actual result | Status |
|---|---|---|---|---|
| P5.2-REG-01 | Enter a synthetic incident, choose Save as draft | Draft is saved; button indicates saving; generated EFM-FIR ID appears on details; registrar is the signed-in account | Source changed; static checks/build pending; not browser tested | NOT RUN |
| P5.2-REG-02 | Submit a new synthetic incident | Submitted state is selected by the Submit incident action; user sees submitting feedback; no Clari5 request occurs | Source changed; backend workflow/browser not run | NOT RUN |
| P5.2-FIN-01 | Enter recovery greater than loss | Net loss shows negative amount, inline validation appears, and save/submit are disabled; backend validation remains authoritative | Source changed to mirror existing backend validation; UI not browser tested | NOT RUN |
| P5.2-REF-01 | Deactivate a type, subtype, branch, or remove a channel from active values; cancel confirmation | Cancellation makes no change; confirmation explains historical records remain; successful change gives clear feedback | Source changed; no authorized reference API call or browser UAT run | NOT RUN |
| P5.2-REF-02 | Simulate a failed reference create/update | Typed unsaved values remain in the form and a readable API error is shown | Source changed to clear forms only after successful save; failure path not exercised | NOT RUN |
| P5.2-DATE-01 | Compare dates in registry, details, dashboard, profiles, and intelligence | Date-only fields use a consistent day-month-year display without timezone day shifts; unknown values say Not recorded | Shared UTC date formatter implemented; visual check not run | NOT RUN |
| P5.2-DASH-01 | Review expanded dashboard metrics | Affected branch count appears once; currency totals remain aligned and separate | Duplicate branch metric removed; data reconciliation and browser check not run | NOT RUN |

## Test environment and evidence

### Current business-usability increment (2026-11-17)

- Registration and incident detail now present incident identification, information, financial, control, and optional related-record steps in business terms. Detailed narrative and amount involved use existing incident/financial columns; no migration was added.
- Reports now expose the existing API filters for dates, category/type, branch (including not specified), status, severity, and channel. The grouped branch report is available. Incident CSV includes amount involved from `FinancialImpact.total_exposure` alongside existing approved fields.
- Dashboard primary KPIs now foreground registered, submitted, confirmed, and affected-branch counts; secondary status/follow-up counts remain available in a collapsed section.
- Incident detail provides a permission-gated link to matching audit history. No roles or permissions were changed.
- Python compilation passed; `npm run build` passed, including `tsc -b`. Backend tests were **not run** because `TEST_DATABASE_URL` is unset. The test fixture destructively recreates `public`; its fallback target was not independently verified safe. No database connection or migration command was run in this increment. Browser UAT was not run.
- The current code changes therefore require isolated PostgreSQL regression execution before UAT sign-off.

- Latest completed backend automated suite: **70 passed** on a newly created isolated PostgreSQL test database; pytest rebuilt only that test database's `public` schema. A rerun after the latest UI-only change stalled before test output and was interrupted, so it is not counted as a pass.
- Migration test: **pass** from revision 0004 to 0005 on a separate isolated local database. It preserved a synthetic incident and existing tables and verified new tables, foreign keys, indexes, and the 0005 revision.
- Synthetic demonstration seed: **pass**, 8 incidents, 3 entities, 3 victims, and 3 indicators loaded into an isolated database with `UAT` names; a second run made no changes, and encrypted entity/victim/indicator values decrypted with the local UAT keys.
- Latest TypeScript check: **pass**. Latest production build attempt: **not verified**; Vite could not start its esbuild subprocess (`spawn EPERM`). Browser-driven tests are not configured; interactive scenarios remain for UAT.
- Configured database: read-only `alembic current` returned `0005 (head)`. No upgrade, reset, drop, truncate, or seed was run against it. This differs from the earlier reported revision 0004 and must be reconciled before any deployment action.

The UAT seed uses exact fraud type labels requested for demonstration, approved existing source/status rows, and explicitly synthetic `UAT` branch/profile values. It must only target a local database with `uat` or `test` in the database name. Local-only UAT encryption/HMAC keys are stored in ignored `backend/.env.uat`; never reuse these keys in a bank environment.

## Scenarios

| ID | Scenario | Expected result | Actual result | Status |
|---|---|---|---|---|
| DB-01 | Inspect Alembic chain/current revision | Single forward head; report actual configured revision without writes | Heads show 0005; configured DB returned 0005 | PASS |
| DB-02 | Upgrade isolated revision 0004 to 0005 | New schema objects present; old tables and incident/financial record preserved | Isolated migration verifier passed | PASS |
| DB-03 | Rollback handling | Downgrade is refused; recovery uses backup restore or a corrective forward migration | 0005 is explicitly forward-only; no downgrade attempted | PASS / documented |
| AUTH-01 | Login, logout, invalid/expired/revoked tokens | Secure login works; revoked/invalid sessions are denied | Existing authentication integration tests passed | PASS (automated) |
| INC-01 | Register and update incident | Required validation, generated reference, authenticated registrar, financial consistency, audit history | Existing incident lifecycle tests passed | PASS (automated) |
| INC-02 | Search, filter, sort, paginate incident register | Results and totals reflect query parameters | Existing incident registry tests passed | PASS (automated) |
| INC-03 | Filter incidents by channel and branch; enter a reversed date range | Results match selected references; reversed dates show validation and are not queried | Synthetic channel/branch and date-range API tests passed | PASS (automated) |
| INC-REL-01 | From incident details, search an existing profile or indicator, link it only after user action, or skip | Existing records are reusable; association language remains neutral; identifier matches remain type-specific and masked per permission | Existing backend relationship, duplicate, optional-link and masking tests passed in the latest completed suite; latest UI adjustment passed TypeScript check; browser walkthrough not run | PARTIAL (browser UAT pending) |
| ENTITY-01 | Create, edit, and duplicate-check an entity | Protected identifiers stored encrypted; duplicate identifier rejected | Entity API tests passed; synthetic ciphertext/HMAC assertions passed | PASS (automated) |
| ENTITY-02 | Review association as supervisor; try as officer | Authorized confirmation requires evidence, reason and confidence; history/audit written; officer is denied review | Entity review and denial tests passed | PASS (automated) |
| VICTIM-01 | Create, search, edit, and associate victim | PII is masked by role and encrypted at rest; duplicate identifier rejected | Victim API tests passed; update, search, and two-currency links verified | PASS (automated) |
| VICTIM-02 | From Incident Details, search/link a victim, create a new victim linked to the incident, inspect link history, and remove a mistaken association | Links are explicit and optional; create+link is one transaction; duplicate links are rejected; removal is permission-checked and audited; only authorized roles see permitted fields | Focused synthetic API coverage added. Not executed: isolated PostgreSQL test port `localhost:54329` is unreachable in this workspace. TypeScript check passes; browser flow not run. | NOT RUN (DB unavailable) |
| IND-01 | Register/search exact repeated indicator | Matching incident history and exposure are grouped by currency; unauthorized reveal/search is denied | Indicator tests passed for exact search, masking, reveal, two currencies, and denied roles | PASS (automated) |
| DASH-01 | Dashboard filters and financial aggregation | Database-backed counts respond to filters; currencies remain separate | Existing dashboard/filter/multi-currency tests passed | PASS (automated) |
| RPT-01 | CSV report export | Permission-checked, filtered, injection-safe output and export audit | Existing CSV export tests passed | PASS (automated) |
| RPT-02 | Report on historical victim/entity/indicator associations and cross-incident links | Authorized association/history summary can be filtered and exported | Endpoints and synthetic regression coverage added; execution awaits a confirmed isolated `TEST_DATABASE_URL` | NOT RUN |
| REF-01 | Maintain approved reference values | Authorized administrator can maintain approved categories, types, channels, and branches; workflow statuses remain controlled | Category/type/branch creation and channel configuration are available; status/severity values are fixed; correction/deactivation workflows are incomplete | PARTIAL |
| AUD-01 | Review protected-data access and actions in audit trail | Sensitive searches/views and changes have actor/action/reference audit events | Existing audit assertions plus entity/indicator audit assertions passed | PASS (automated) |
| RBAC-01 | Exercise role endpoint matrix, including Administrator | Backend denies disallowed reads/changes; administrator has only oversight scope | Expanded endpoint matrix and role-catalog tests passed | PASS (automated) |
| UI-01 | Click through all navigation pages and actions | No broken route, dead action, or misleading success state | Route map inspected; latest production build is unverified; no browser automation/manual walkthrough run | NOT RUN — perform with UAT users |
| UI-02 | Login/logout and responsive behavior in supported browsers | Pages render, forms and navigation work at supported screen sizes | No browser automation is configured | NOT RUN — perform with UAT users |
| UAT-01 | Review synthetic dataset through the application | Eight requested fraud examples, multiple currencies/branches/parties, and repeated indicators are discoverable | Seed completed on isolated UAT DB (8 incidents, 3 entities, 3 victims, 3 indicators); interactive review remains | PARTIAL |
| ID-01 | Configure a new fraud type code, preview, then register | Preview is read-only; the saved incident receives `WEG-{CODE}-001`; duplicate code rejected | Implemented and synthetic API test added; test DB unavailable for execution | NOT RUN |
| ID-02 | Register concurrently for the same type and retry the same request | Unique increasing IDs; same request/body returns the original incident; different body with same request key is rejected | Atomic counter and request fingerprint implemented; concurrent/idempotency API tests added but not executed | NOT RUN |
| ID-03 | Register without subtype, Clari5 alert, or responsible branch | Registration succeeds; alert is optional/manual; branch is displayed as Not specified and filterable | Implemented and API tests added; test DB unavailable for execution | NOT RUN |
| ID-04 | Export the authorized incident register | Original Excel fields, generated ID, control gap, currency, optional branch and alert reference are present; export is audited | Implemented; existing/new tests not rerun for this increment | NOT RUN |
| REF-02 | Configure/deactivate/reactivate a fraud type code and reference values | Unique codes; audit event; no hard deletion; used codes cannot change after IDs exist | Implemented with API coverage for new-type code setup; not executed in this increment | NOT RUN |
| DASH-02 | Filter dashboard to records with no responsible branch | KPIs/charts remain filter-consistent; branch chart explicitly groups Not specified; currencies remain separate | Source implements the filter and grouping; this increment's test execution pending | NOT RUN |
| UX-01 | Register an incident and continue to its historical links | Required incident data is clear; optional amount/narrative can be saved; user is directed to explicitly link existing people, victims, and indicators from details | Frontend build passed; backend regression tests and browser walkthrough not run | NOT RUN |
| RPT-03 | Filter an incident export and branch summary by current selections | Export rows and grouped report use the same selected reference/date filters; unassigned branches remain explicit | Frontend build passed; API tests added/updated but not run in this increment | NOT RUN |
| FIN-01 | Update exposure and loss values, including currency | Amount involved, loss, and recovery remain associated with one currency; a currency change requires all three amounts to be supplied | Validation and synthetic tests added; tests not run in this increment | NOT RUN |
| SEARCH-01 | Search incidents, people/organizations, victims, and indicators from Historical Intelligence | Results are record-type labeled, incident filters are consistent, links follow role permissions, and sensitive identifiers use exact protected matching | Dedicated page and filters implemented; TypeScript/build pass; API and browser scenarios not run in this increment | NOT RUN |
| HIST-01 | Export victim, entity, and indicator history | Only authorized association fields are exported; victim PII is omitted and indicator values are masked; export is audited | Synthetic API regression tests added; tests not run in this increment | NOT RUN |
| HIST-02 | Export shared victims, entities, and indicators across incident pairs | Shared records and incident references are shown as recorded associations, without implying wrongdoing; module read permissions are required | Synthetic API regression tests added; tests not run in this increment | NOT RUN |
| RPT-04 | Apply date/type/branch/status/severity/channel/currency filters to history reports | Selected dimensions filter association rows consistently; unassigned branch and currencies remain explicit | Filter parameters and API implementation added; tests not run in this increment | NOT RUN |
| DATE-01 | Confirm occurrence/detection/registration date definitions | Business owner approves semantics before migration or historical mapping | Recommendation recorded in `DATE_MODEL_RECOMMENDATION.md`; no migration or backfill | PENDING BUSINESS DECISION |
| AUD-02 | Open incident audit excerpt and full Audit Trail | Users with `audit.view` see recent events with exact incident reference; users without it see neither excerpt nor link; no sensitive values are exposed | Exact reference filter and permission-gated excerpt implemented; API test added, not run; browser UAT not run | NOT RUN |
| DASH-REC-01 | Review recovery trend and export with multiple currencies | Monthly recovery is grouped by month and currency; no cross-currency total is shown; report filters match dashboard filters | API/UI/report implementation and synthetic API assertions added; backend tests not run in this increment | NOT RUN |
| LINK-POLICY-01 | Remove and later review an incorrect entity or indicator association | Only approved roles may remove; profile remains; removal reason, actor, time, and inactive association remain auditable | Recommendation documented; implementation deferred pending EFM management approval | PENDING BUSINESS DECISION |

| DASH-CHART-01 | Request dashboard charts with multiple months and currencies, then filter all dashboard sections and drill down from chart points | Monthly loss and recovery match source records per month/currency; dashboard sections share filters; selected chart dimension opens matching Incident Registry filters; unassigned branch remains represented | Regression cases added. Not executed: no verified isolated `TEST_DATABASE_URL`; browser walkthrough not run. | NOT RUN |
| DASH-UX-01 | Review dashboard headline measures, change filters, open a chart result, and open a recent incident | Headline status counts are not repeated; filters apply consistently; chart drill-down and incident links open matching records; loading/empty/error states are accurate; currencies remain separate | Source updated and production build passed. No browser/API walkthrough performed in this increment. | NOT RUN |
| NAV-01 | Review sidebar on desktop expanded/collapsed and mobile for each available role | Expanded/mobile entries show only the module icon and name; collapsed entries retain accessible names/tooltips; destinations match page purpose; unauthorized entries remain hidden | Source updated and TypeScript/build passed. Interactive and role-by-role browser checks not run. | NOT RUN |
| NAV-02 | Scroll long pages on desktop with sidebar expanded and collapsed; open the mobile drawer and review a long page | Sidebar remains fixed; main content scrolls independently; collapse/expand control is at the top with confidentiality notice beneath; mobile close/privacy controls do not overlap logo, navigation, content, or header | Layout source updated; TypeScript/build passed. Desktop and mobile browser walkthrough not run. | NOT RUN |

| LINK-ENTITY-INDICATOR-01 | As an authorized officer, open an entity profile, exact-check an indicator already linked to another profile, explicitly add/link it, then open the indicator profile | Exact type-scoped lookup warns about matching profiles; action links/reuses a shared indicator only after confirmation; entity and indicator profiles show authorized relationships and related incidents; duplicate links return a clear conflict; association is audited without raw values | Regression test added for API path, masking, indirect incident links, duplicate rejection, audit, and denied manager access. Not executed pending verified isolated PostgreSQL target; browser UAT not run. | NOT RUN |

| LINK-ENTITY-INDICATOR-02 | As an unauthorized role, attempt entity-indicator linking directly through the API and inspect profile responses | Backend rejects linking; unauthorized users do not receive indicator values or entity relationship details | Existing permission dependencies inspected; new negative API assertion added. Execution pending verified isolated PostgreSQL target. | NOT RUN |

## UAT execution sign-off

Before management or business UAT, use named UAT accounts with least-privilege roles, confirm the target database name/revision in the change record, and complete UI-01/UI-02/UAT-01. Record tester, date, browser, test account role, result, and defect reference in the table above. Do not use live customer identifiers or copy synthetic profiles into the operational database.
