# Actual AI Test Results

**As of 27 November 2026.** No local model execution has been verified in this environment.

| Check | Actual outcome |
|---|---|
| Ollama installation | Not found on PATH during inspection |
| Configured model `qwen3.5:4b` available locally | Not verified; Ollama unavailable |
| Ollama API connectivity | Not available to test |
| Windows hardware/RAM/GPU | WMI/CIM inventory access denied; GPU inventory unavailable |
| Model inference | Not run; no model installed/downloaded |
| Natural-language model plan | Unit tested with synthetic model-output fixtures only; not a real inference result |
| AI summary factuality/citation | Not evaluated on generated model output |
| Amharic | Not evaluated |

## Current implementation verification (27 November 2026)

| Check | Actual outcome |
|---|---|
| Focused synthetic Intelligence backend/API tests | 29 passed, 0 failed; one Starlette `httpx` deprecation warning |
| Python compilation (`app` and `tests/unit`) | Passed |
| PowerShell parsing for setup/start/stop/check/common scripts | Passed |
| Frontend TypeScript + production Vite build | Passed (2,311 modules transformed) |
| `git diff --check` | Passed; Git emitted line-ending conversion notices only |
| Local PostgreSQL demo setup, migration and login | Not run: a safe empty local `efm_fir_demo` database was not verified |
| Full backend suite | Not run: repository DB fixtures may drop/rebuild `public`, and no verified disposable PostgreSQL test DB was available |
| Authenticated browser walkthrough / responsive behavior | Not run: no local DB-backed demo account was available |
| Actual Ollama inference | Not run: Ollama/model unavailable and hardware inventory access denied |

Therefore the required result “actual AI response from a local model” is **not yet achieved or verified** in this environment. The application now contains a real Ollama request path and honest model availability check, but actual model execution depends on a user-approved local Ollama/model setup. It does not fake the result.

## Candidate details

Ollama's model catalog lists `qwen3.5:4b` around 3.3–4.0 GB. The official Qwen/Qwen3.5-4B model card identifies Apache-2.0. The local quantized package, runtime, checksum/provenance, hardware compatibility and Bank approval still require review. [Ollama model catalog](https://ollama.com/library/qwen3.5), [official model card](https://huggingface.co/Qwen/Qwen3.5-4B), [Ollama Windows install](https://ollama.com/download/windows).

## Synthetic regression checks

Backend tests verify query text reaches the local-model adapter when the local model reports available, the returned plan is validated against a strict Pydantic schema and approved fixture labels, calculations are performed with Python, source references are returned from the fixture, model output cannot add arbitrary query fields, and unavailable local AI returns a labeled deterministic fallback. These tests use mocked model responses; they do not demonstrate inference or model quality.
