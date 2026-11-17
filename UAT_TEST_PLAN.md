# EFM-FIR UAT Test Plan

## Test environment and evidence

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
| RPT-02 | Report on historical entity/indicator associations | Authorized association/history summary can be filtered and exported | Current reports cover incident registers and grouped incident summaries; entity/indicator reports are not implemented | NOT IMPLEMENTED |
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

## UAT execution sign-off

Before management or business UAT, use named UAT accounts with least-privilege roles, confirm the target database name/revision in the change record, and complete UI-01/UI-02/UAT-01. Record tester, date, browser, test account role, result, and defect reference in the table above. Do not use live customer identifiers or copy synthetic profiles into the operational database.
