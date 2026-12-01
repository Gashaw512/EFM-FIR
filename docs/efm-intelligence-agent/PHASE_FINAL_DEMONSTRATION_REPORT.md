# Phase Final Demonstration Readiness Report

**Date:** 27 November 2026  
**Branch:** `prototype/efm-intelligence-synthetic`  
**Scope:** local synthetic demo only; not production, UAT, merge, or deployment approval.

## Current result

The existing Phase D workspace now has a live optional Ollama path configured for the locally installed `qwen3.5:0.8b`. Ollama was verified at loopback `127.0.0.1:11434`, and a real model-backed request passed through the FastAPI intelligence query route. Python returned the authoritative synthetic comparison and citations. Ollama generated a qualitative explanation from minimized derived evidence.

The 0.8B model's structured plan for the tested comparison was valid JSON but semantically incorrect. The server rejected it, resolved the explicit dates and department with deterministic Python, and labeled that fallback honestly. The demo has an actual AI-generated explanation, but this test does **not** establish that this model can reliably interpret analytical plans. Unsupported numeric and synthetic source-reference claims in AI explanations are rejected.

The setup/start/stop/check scripts and the new `verify-ai-demo.ps1` are implemented. A local PostgreSQL `efm_fir_demo` database was not verified; setup, migrations, seeded-account login, full app startup, and real browser navigation are therefore not verified.

## Verification performed on 27 November 2026

- Live Ollama model/API/listener preflight: passed; exact model tag `qwen3.5:0.8b`, loopback-only listener.
- Actual FastAPI route inference: passed, HTTP 200, using a synthetic test principal and audit sink; no database connection. Verified periods, 3 vs 1 Python counts, four expected synthetic incident references, and a local AI qualitative explanation.
- Focused Intelligence backend/API tests: **32 passed, 0 failed**, with one Starlette deprecation warning.
- Focused suite: **32 passed, 0 failed**, one Starlette `httpx` deprecation warning. Python compilation passed. Six PowerShell scripts parsed; Ollama installation/API/model/loopback preflight passed. Frontend `tsc -b` and Vite production build passed. `git diff --check` passed (line-ending notices only).
- `verify-ai-demo.ps1` wrapper could not run because `.env.demo` does not exist; setup was not run without a verified isolated PostgreSQL demo database. The live Python route verifier did pass using temporary synthetic process environment settings and test auth/audit dependencies, with no database connection.
- Not verified: real JWT login, PostgreSQL-backed setup/migrations, full destructive database test suite, React browser end-to-end, responsive browser rendering, model factuality beyond the tested sample, Amharic, or performance benchmarking.

## Files delivered or updated

- Scripts: `setup-demo.ps1`, `start-demo.ps1`, `stop-demo.ps1`, `check-demo.ps1`, `verify-ai-demo.ps1`, and `scripts/Demo.Common.ps1`.
- Verification runner: `backend/scripts/verify_local_ai_demo.py`.
- Local AI, bounded-plan validation, semantic fallback, qualitative output guard, central synthetic configuration, API and tests.
- Setup, troubleshooting, configuration, result and user guides under this directory.

## Security boundary

Demo mode requires the dedicated PostgreSQL database `efm_fir_demo` on loopback; application HTTP clients must also be loopback. The model receives no DB access, SQL execution, real incident/customer data, or write capability. Synthetic calculations and source references are authoritative. No production/UAT database, live Clari5, external AI, secret, role, or production configuration was used or changed.

## Remaining gates

1. Verify/create an empty local PostgreSQL `efm_fir_demo` database, then run setup and test both existing-role demo logins.
2. Run the React/browser workflow and responsive viewport checks against that local demo instance.
3. Decide whether `qwen3.5:0.8b` plan quality is acceptable; its tested plan was rejected and used deterministic interpretation fallback.
4. Conduct broader model factuality, injection, language, and performance evaluation before presenting any operational capability.
5. Obtain the Bank's separate model artifact/license approval before non-synthetic use.
