# Phase E Validation Report

**Date:** 26 November 2026
**Branch:** `prototype/efm-intelligence-synthetic`
**Scope:** validation, focused safety corrections, documentation. Synthetic data only. No merge, deployment, database migration, production access or live Clari5 connection.

## Executive result

The Phase D prototype contains working synthetic-only assistant, deterministic analytics, source report import, report preview/export and process-local coordination endpoints. This phase strengthened several checks and reports a focused unit/API test run of **25 passed, 0 failed**. This is not an authenticated browser demonstration, persistent workflow verification, database integration test, or production readiness assessment.

## Findings and changes

- Added creator-versus-reviewer separation for request review, clarification return and close. The same authenticated user cannot perform those checker actions on a request they created, even when the existing role has both relevant demonstration permissions.
- Removed internal creator and actor identifiers from coordination responses while retaining them in process memory for the demonstration control.
- Restricted optional Ollama configuration to loopback HTTP origins without credentials, path, query or fragment. Redirects are not followed, preventing a loopback URL from redirecting a server request to another host.
- Made the financial-exposure report preview render exact backend amount strings, avoiding a JavaScript floating-point conversion in display.
- Coordination report preview and workbook export use coordination request records, status, due-date period and request references; they do not describe these as incident statuses or include incident financial summaries as coordination performance.

## Test matrix

| Area | Current evidence | Status |
|---|---|---|
| Authentication/session | Protected API rejects anonymous access (HTTP 401 observed in prior Phase D local smoke); unit tests verify protected route dependencies | Partly verified; no authenticated session walkthrough |
| Existing RBAC | API tests exercise current permission requirements through synthetic dependency overrides; no permission catalog edits | Unit/API verified; real account matrix unverified |
| Assistant | Deterministic answer and fallback covered; prompt text is not supplied to local summarizer | Unit/API verified |
| Fraud analytics | Fixture calculations and response schemas covered by focused tests | Unit/API verified |
| Period comparisons | Current/previous period logic covered by synthetic tests | Unit/API verified |
| Currency separation | Currency-grouped totals and no conversion behavior covered | Unit verified |
| CSV import | Synthetic download/validation/import tests cover valid and invalid files | Unit/API verified |
| XLSX import | Synthetic workbook download/validation/import tests cover valid and invalid files | Unit/API verified |
| Management report generation | Report endpoints and report types tested through API/service tests, including coordination due-date filtering | Unit/API verified; interactive preview not browser-tested |
| Excel export | Export response and coordination workbook headings/rows covered by focused tests | Unit/API verified; spreadsheet application rendering unverified |
| Coordination request creation | Synthetic API and service tests cover creation and fixture constraints | Unit/API verified |
| Department assignment | Synthetic department selection and reassign history tested; departments are demo constants | Unit verified; no directory integration |
| Department responses | State transition and response path tested | Unit verified |
| Clarification | Return and resubmission path tested | Unit verified |
| Reassignment | Department change and history event tested | Unit verified |
| Review and closure | Lifecycle tested; self-review/self-clarification/self-close rejected | Unit/API verified |
| Audit trail | Audit metadata assertions verify action events without retaining free-text payloads | Unit verified; database persistence not tested |
| Unauthorized access | Anonymous access and missing permission paths tested | Unit/API verified; no live identity provider |
| Responsive UI | Responsive layout classes inspected; no authenticated browser or viewport harness available | Unverified at runtime |
| Restart behavior | Coordination service initializes/reset state in process; not persisted | Source behavior verified; restart was not exercised against a running authenticated app |

## Executed checks

- Focused tests: `backend\.venv\Scripts\python.exe -m pytest --confcutdir=tests/unit -p no:cacheprovider tests/unit/test_intelligence_demo.py -q` — **25 passed, 0 failed** (one Starlette deprecation warning).
- Python compilation for changed backend modules — passed.
- `git diff --check` passed after final source and test changes.
- Frontend production build (`npm run build`) passed, including TypeScript project build and Vite production bundle. Sandboxed Vite initially failed with Windows `spawn EPERM`; rerunning with the required elevated process permission passed.

The focused run avoids `backend/tests/conftest.py`, whose fixtures drop and rebuild PostgreSQL `public`. No database-backed tests were run. No test database was connected to.

## Boundaries and next gate

Coordination remains process-local, synthetic, non-durable and single-process only. Existing role permissions are reused for demonstration; department scope, employee assignment and new production permission grants require approval. Before an authenticated demonstration, provide an independently verified disposable database or an approved non-database test harness plus synthetic accounts. Do not use real users or UAT/production records for this purpose.

The next validation gate is authenticated browser testing with synthetic accounts, including actual role restrictions and responsive layouts. Then, separately, obtain IT/Security approval for an isolated model runtime and evaluate it with a pinned synthetic question set. No local model was available or evaluated in this phase.
