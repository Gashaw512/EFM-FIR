# Actual AI Test Results

**Updated:** 27 November 2026. **Scope:** synthetic local inference/API only. No production/UAT database, real banking data, Clari5, external AI, merge, or deployment was used.

## Environment observed

- Ollama's local `/api/tags` listed `qwen3.5:0.8b`; reported model blob size was 1,322,069,277 bytes.
- `http://127.0.0.1:11434` responded. `netstat` showed only `127.0.0.1:11434` listening. The initial `Get-Command ollama` lookup did not find the CLI, but diagnostics resolved it from the Windows install path and verified the local API/model.
- User-reported hardware: Windows 10 Pro, 7.69 GB RAM, Intel UHD 770. CIM hardware inventory was denied to this process, so no GPU or performance claims are made.

## Live model and FastAPI query

Executed `backend/scripts/verify_local_ai_demo.py` with the configured 500-token limit. It sends a question through the existing FastAPI `/api/intelligence-demo/query` router to local Ollama and Python analytics. The test supplies an in-memory synthetic authentication context and audit sink; it makes no PostgreSQL connection and does not test actual JWT login.

Question: "Compare confirmed fraud incidents in Digital Banking between January to March 2026 and April to June 2026 and explain the major change."

Observed: HTTP 200. Python resolved the explicit date ranges and Digital Banking filter; it calculated 3 confirmed incidents for Jan-Mar and 1 for Apr-Jun, returning `SYN-EFM-001`, `SYN-EFM-003`, `SYN-EFM-005`, and `SYN-EFM-008`. Ollama generated this qualitative explanation: "Confirmed fraud incidents in Digital Banking decreased between the first and second periods, indicating a reduction in activity rather than an increase." It contained no digits or incident IDs.

**Plan limitation:** The 0.8B model returned valid JSON but selected an unrelated financial intent and unrelated filters during the live comparison attempt. Semantic validation rejected that plan. Python handled the explicit comparison, and the API labeled the interpretation engine `Deterministic validated fallback`; the qualitative wording was an actual local AI output. The product does not claim the model successfully interpreted that question's analytical plan.

A raw completion during tuning included unsupported currency totals and cause-like commentary. The application rejected that text. Summarization was then restricted to qualitative Python-derived findings, and generated numeric values or synthetic source IDs are rejected. This does not establish general model factuality.

## Verification results

| Check | Result |
|---|---|
| Ollama API, exact model tag, loopback-only listener | Passed |
| Live model-backed FastAPI query | Passed: HTTP 200 |
| Python periods, counts, filters, source references | Passed: 3 vs 1; four fixture references |
| Actual generated qualitative explanation | Passed |
| Unsupported numeric/reference output rejection | Passed in unit tests and live-response assertion |
| Focused Intelligence backend/API suite | 32 passed, 0 failed; one Starlette `httpx` deprecation warning |
| Python compilation | Passed |
| PowerShell script syntax and Ollama preflight | Passed: 6 scripts parsed; installed/API/model/loopback checks passed |
| Frontend TypeScript and production build | Passed: `tsc -b` and Vite production build |
| `verify-ai-demo.ps1` wrapper | Not run successfully: `.env.demo` is absent because database-backed demo setup was not performed; the Python route verifier was run directly with temporary synthetic process environment settings |
| Real JWT login, PostgreSQL-backed demo setup, React browser flow | Not tested; no safe empty local demo DB/account was verified |
| Full DB-backed test suite | Not run; fixture can drop/rebuild `public` and no isolated disposable database was verified |
| General factuality, full prompt-injection evaluation, Amharic, performance benchmark | Not certified; only the synthetic test described above was run |

## Model provenance

The Ollama catalog lists `qwen3.5:0.8b` around 1.2 to 1.3 GB; the official Qwen/Qwen3.5-0.8B model card identifies Apache-2.0. This upstream identification is not Bank approval or verification of the exact local quantized artifact. [Ollama Qwen3.5 catalog](https://ollama.com/library/qwen3.5), [official Qwen 0.8B model card](https://huggingface.co/Qwen/Qwen3.5-0.8B).
