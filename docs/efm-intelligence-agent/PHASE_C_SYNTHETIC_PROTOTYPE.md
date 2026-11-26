# Phase C — EFM Intelligence Synthetic Prototype

**Status:** Implemented in a development branch; not production integration or management approval.  
**Branch:** `prototype/efm-intelligence-synthetic`  
**Data boundary:** all intelligence/report examples are fixed or uploaded synthetic data. No live incident records, Clari5 connection, production credentials, or external AI API are used.

## What is implemented

- A permission-filtered **EFM Intelligence** workspace at `/efm-intelligence`, using the existing React, FastAPI, JWT/RBAC, design tokens, and audit table.
- A small deterministic retrieval demonstration over six fixed synthetic confirmed incidents. The API supports summaries, categories, methods and financial totals by original currency. It returns source references and retrieval time. Oversight-only users receive aggregate output without record-level references.
- A Clari5 report snapshot importer for explicitly synthetic CSV and XLSX files. It accepts only the exact three approved synthetic alert references and their approved fixture values (plus the fixed header/schema), reports accepted/rejected rows, calculates alerts and monitored amounts separately by currency, and does not retain the file or create incidents. This exact-fixture allowlist prevents a real report from being made eligible merely by adding a synthetic marker.
- A side-by-side source comparison and management-summary draft. Clari5 monitoring rows/alerts and confirmed incident counts remain separately labeled. Similarity is not interpreted as a confirmed relationship, causal link, or fraud finding.
- Synthetic sample CSV and XLSX downloads, source/citation and calculation notes, imported/retrieved timestamps, and a clear deterministic-mode banner.
- Existing permissions only: EFM retrieval requires `incident.view` or `incident.oversight.view`; report import requires `report.view`. Backend dependencies enforce permissions. No role grants were changed.
- Existing audit events record synthetic query/import action and aggregate counts only. Prompts, report contents and uploaded files are not written to audit records.

## Explicit limitations

- **No AI model was used.** Responses and management wording are deterministic. This is labeled in the UI and API. No local inference runtime/model was installed or invoked in this prototype. Ollama/model feasibility remains an isolated development evaluation and approval item.
- The EFM fixture is not a database adapter and is not representative of actual bank records. It is intentionally fixed synthetic test content.
- The report parser demonstrates a narrow approved sample schema, not arbitrary Clari5 exports. It rejects unexpected headers rather than silently dropping columns. It performs no deduplication against prior files because reports are ephemeral; a hash-derived display reference is not a persistent idempotency control.
- The cross-source comparison uses monthly counts from different populations and measures. It does not infer matched records.
- No knowledge-document retrieval, ticketing/coordination engine, browser automation, Clari5 database adapter, external communication, or write-back action is implemented.
- API execution uses the existing application database connection for identity/authorization and minimal audit records. It does not query incident tables for prototype retrieval. Use only a development instance with synthetic data for evaluation.

## Run locally

1. Start the existing EFM-FIR backend and frontend using the repository's normal development setup. Do not point a test suite at UAT or production. The feature reuses existing dependencies (`openpyxl`, `python-multipart`, Recharts, Lucide, React Query); it adds no package.
2. Sign in with an existing development user whose existing role has `incident.view`, `incident.oversight.view`, and/or `report.view`.
3. Open **EFM Intelligence** from the Workspace sidebar, or use **Open synthetic intelligence demo** in Historical Intelligence when permitted.
4. Ask one of the suggested questions. Review the deterministic-mode label, timestamp, calculation definition and synthetic incident references.
5. In the report panel, download the synthetic CSV or XLSX sample. Upload it; inspect accepted/rejected rows, per-currency aggregates, source row references, cross-source chart and management-summary draft.

No environment variables or database migrations are required. The endpoint path is under `/api/intelligence-demo`. Upload size is capped at 1 MB and row count at 500. Uploads are parsed in memory only.

## Verification record — 26 November 2026

- **Passed:** Python syntax compilation (`python -m compileall -q backend/app backend/tests/unit`). This checks syntax only, not imports/runtime execution.
- **Passed:** TypeScript project check and frontend production build (`npm run build`, including `tsc -b` and Vite bundle). The build was run outside the sandbox because esbuild subprocess creation was denied inside it.
- **Passed:** `git diff --check`.
- **Phase C.1 follow-up:** 13 focused synthetic prototype tests passed from the existing isolated `backend/.venv`, using `--confcutdir=tests/unit` to avoid loading the schema-dropping test fixture. Security/API behavior was tested using fake audit-only persistence, with no PostgreSQL connection. See [Phase C.1 Verification Report](PHASE_C1_VERIFICATION_REPORT.md).
- **Limited local runtime check:** frontend route shell returned HTTP 200; unauthenticated prototype API call returned HTTP 401. Authenticated API and browser-role behavior remain unverified.
- **Not available:** no `ollama` executable/model was found in PATH. Hardware inventory was inaccessible, so no model was installed/downloaded or invoked; deterministic mode remains the only implemented behavior.
- **Database:** no schema or migration change. Database-backed tests were not run because an isolated disposable PostgreSQL test database could not be verified; the repository fixture drops and recreates `public`.
