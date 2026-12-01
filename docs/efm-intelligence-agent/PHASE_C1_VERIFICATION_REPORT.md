# Phase C.1 — Verification Report

**Date:** 26 November 2026  
**Branch:** `prototype/efm-intelligence-synthetic`  
**Scope:** local verification only. No merge, deployment, production access, Clari5 connection, or database migration.

## Environment and safety

- Used the existing isolated `backend/.venv` (Python 3.12.7, pytest 8.4.2, openpyxl 3.1.5).
- Ran only `backend/tests/unit/test_intelligence_demo.py` with `--confcutdir=tests/unit`; this explicitly excluded `backend/tests/conftest.py`, whose session fixture drops and recreates `public`.
- API tests use a minimal FastAPI test app, dependency overrides, and an in-memory audit-only fake. They do not connect to PostgreSQL. The fake records inserted audit objects and verifies no incident/report records are written.
- No schema/migration changes or DB fixture execution occurred.

## Verification results

| Check | Result | Evidence / limit |
|---|---|---|
| Focused prototype tests | **13 passed** | `.\.venv\Scripts\python.exe -m pytest --confcutdir=tests/unit -p no:cacheprovider tests/unit/test_intelligence_demo.py -q` from `backend`. One Starlette/httpx deprecation warning. |
| Python syntax compilation | **Passed** | `python -m compileall -q backend/app backend/tests/unit`. Syntax check only. |
| Frontend TypeScript + production bundle | **Passed in Phase C turn** | `npm run build` ran successfully with TypeScript and Vite. It was not rerun in Phase C.1 because frontend source did not change in this verification phase. |
| Git whitespace check | **Passed** | `git diff --check`. |
| Authenticated browser walkthrough | **Not run** | The SPA route shell was reachable, but no approved synthetic login account or browser automation was available. API behavior was exercised using dependency overrides, not real JWT/database login. |
| Real PostgreSQL integration | **Not run** | The new behavior needs no domain DB data; audit writes were tested using a fake adapter. No disposable PostgreSQL cluster was independently verified. |

The test run covers 401 unauthenticated access; 403 for missing permissions; authorized query and report access; download permission checks; CSV and XLSX handling; invalid file/header/date/value; upload over 1 MB; row-level failures; strict approved synthetic records; sensitive-like value non-echo; audit metadata minimization; currency aggregation; citations and oversight reference masking; and report-only persistence behavior.

During follow-up, local loopback ports 5173 and 8000 were listening. `GET http://127.0.0.1:5173/efm-intelligence` returned HTTP 200 (SPA route shell), and an unauthenticated `POST /api/intelligence-demo/query` returned HTTP 401. This confirms the local route shell and anonymous API denial only; it is not an authenticated browser test or a visual/responsive check.

### Upload cannot create or change incidents

The import service only returns a result object. The route writes one existing audit entry with accepted/rejected counts and does not call incident services or add an incident/report model. Tests use a fake database that captures all `add()` calls and verify only `intelligence_demo` audit records are added. This is a code-path/unit integration result, not a database integration test.

## UI verification

The Phase C frontend build passed. This validates TypeScript and bundling, not live browser behavior. Navigation, responsive rendering at breakpoints, CSV/XLSX interaction in a browser, chart rendering, and role-specific behavior with real accounts remain **not runtime verified**. The relevant frontend checks are manual UAT items in the walkthrough below.

**Walkthrough when a development server and synthetic account are available:**

1. Sign in with an existing development user permitted for `incident.view` and/or `report.view`.
2. Use the Workspace sidebar entry or the contextual link from Historical Intelligence/Reports. A direct route with no qualifying permission should show the existing unauthorized view; backend endpoints return 401/403 as tested.
3. Submit a suggested synthetic question. Confirm the deterministic-mode label, retrieval time, calculation note, and `SYN-EFM-*` source references. An oversight-only account should see no record-level references.
4. Download both provided sample files; upload them and confirm the preview values, original source row references, currency-separated totals, invalid-row reasons, and the comparison caveat.
5. Resize to mobile and verify the page remains scrollable and controls/table are usable.

## Defects and remaining risks

- The first focused run found a stale test fixture using pre-allowlist synthetic values. The test row was updated; the subsequent 13-test run passed. No importer defect remained from that finding.
- Ollama was not installed. `nvidia-smi` was unavailable and system hardware queries were denied by the execution environment. RAM/GPU suitability therefore could not be established, so no model or Ollama package was installed and no model weights were downloaded.
- The local prototype still audits through the existing application database when running normally; retrieval itself is fixed synthetic fixture data and does not query incident tables. Keep evaluation on a development instance populated only with synthetic data.
- Deterministic summarization remains the only implemented mode. Do not describe the current UI as model-backed.
- API output and report are ephemeral. There is no report history, import deduplication across sessions, long-running task service, or model interaction audit yet.
