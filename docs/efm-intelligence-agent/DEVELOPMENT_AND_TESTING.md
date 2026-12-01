# EFM Intelligence — Safe Development and Testing

## Safe focused backend test

The repository's root backend test configuration includes a fixture that drops and recreates PostgreSQL schemas. For this isolated unit suite, bypass parent `conftest.py` discovery with `--confcutdir=tests/unit`. The tests use synthetic data and a fake audit-session object; they do not connect to PostgreSQL.

From `backend` in PowerShell:

```powershell
$env:DATABASE_URL = 'postgresql+psycopg://demo:demo@127.0.0.1:5432/efm_fir_demo'
$env:EFM_DEMO_MODE = 'true'
$env:FIELD_ENCRYPTION_KEY = '<synthetic-test-only-value-at-least-32-bytes>'
$env:HMAC_LOOKUP_KEY = '<synthetic-test-only-value-at-least-32-bytes>'
$env:AI_ENABLED = 'false'
.\.venv\Scripts\python.exe -m pytest --confcutdir=tests/unit tests/unit/test_intelligence_demo.py -q -p no:cacheprovider
```

The focused suite verifies typed context bounds and ownership, expiry, per-conversation serialization, continuation/filter handling, new-topic filter reset, previous-period validation, malformed and invented model output rejection, API authorization, deployment-profile fail-closed behavior, capability permission filtering, provider adapter response parsing, and deterministic behavior. Mocked model calls are used; no live Ollama service is required. The inert local URL is required for configuration construction but tests do not connect to it.

### Optional live synthetic model-planning evaluation

From `backend`, after an already-installed local Ollama service/model is available and the machine has at least 2 GiB free RAM:

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate_intelligence_model --model qwen3.5:0.8b --output tests\artifacts\intelligence-eval.json
```

The script is synthetic-only, uses a loopback URL, has a RAM preflight, does not install/download weights, does not connect to PostgreSQL, and returns a non-zero status if preflight fails or any expected-plan check fails. It records structured-plan checks and latency, not answer quality or actual deterministic database accuracy. Do not lower the preflight threshold merely to force an evaluation on an overloaded machine.

Do not run the normal full backend suite unless its configured PostgreSQL database has been independently verified as disposable and synthetic. A database name alone is not proof of isolation.

## Frontend validation

The current page sends a conversation UUID, shows prior turns, handles clarification, supports clearing a conversation, and now renders the server-provided overview/profile/capability metadata. From `frontend`:

```powershell
npm run build
```

The production build runs TypeScript project checks and Vite compilation. A build does not verify authenticated browser behavior, model quality, or role behavior at runtime.

## Phase 1 semantic-planning continuation (27 November 2026)

## Increment 5 stabilization (27 November 2026)

- Safe backend unit suite: `88 passed, 0 failed` with one upstream Starlette/httpx deprecation warning. It was run with `--confcutdir=tests/unit`; no root `conftest.py`, PostgreSQL connection, destructive schema fixture, or migration was used.
- `compileall` for the touched provider, planner, orchestrator, schema, and evaluation modules passed.
- Frontend `npm run build` passed (`tsc -b` and Vite). The first sandbox attempt hit `spawn EPERM`; the same build passed after the permitted process-spawn escalation.
- The evaluation first confirmed the Ollama endpoint/model, then stopped at memory preflight (0.75 GiB free). After aligning runtime and evaluation gates, the final run stopped before contacting Ollama at 0.69 GiB free versus 2.0 GiB required. Exit code 2; inference was not attempted.
- Authenticated browser operation and real demo-account/role checks were not performed. The unit suite validates API permissions with test doubles but is not browser or PostgreSQL end-to-end verification.

The response contract now separates `planner_status`, `response_status`, `execution_method`, `explanation_status`, `model_used`, and `fallback_used`. The same hard 2 GiB available-memory floor is enforced before local inference and before model evaluation. No browser flow or live model quality claim should be inferred from these checks.

- Safe focused synthetic suite: **71 passed, 0 failed**, one upstream Starlette/httpx deprecation warning. The earlier run had one quarter-comparison response-shape failure; the named current/previous-quarter output and compatibility facts are now restored and its targeted test passes. A fallback regression test also confirms semantic alias routing and no partial multi-analysis answer.
- Python compilation and `git diff --check`: run for the changed files and passed (see current `PHASE_STATUS.md` record).
- Synthetic semantic evaluation set: 23 cases covering simple/rephrased requests, dimensions, periods, comparisons, financial distinctions, follow-up context, unsupported requests, unauthorized capabilities, prompt injection and malformed output. It is synthetic and is not a measured model benchmark.
- Ollama/model availability: `qwen3.5:0.8b` was found in the existing local Ollama installation. The evaluation harness checked available RAM and stopped before inference because 0.62 GiB was available versus its 2.0 GiB free-memory threshold. No model response, latency or plan-accuracy result is claimed.
- No PostgreSQL connection, migration, frontend source edit, browser session, live source, Clari5, external model API, permission change or deployment was used.

## Earlier evidence record for Increment 1

- Backend focused suite at the time: **58 passed, 0 failed** using the safe command above; one Starlette/httpx deprecation warning was reported. This historical count is superseded for the latest semantic-planning slice by the 70-test result above.
- PostgreSQL: not connected; no migration or database-backed test was run.
- Live Ollama/contextual follow-up: not run in this verification. The contextual interpreter tests mock the provider.
- Frontend `npm run build`: **passed** (TypeScript project build and Vite production bundle). The first sandbox run was blocked when esbuild could not spawn (`EPERM`); the same build passed when rerun with approved elevated execution.
- Python compilation for the changed backend modules and focused test module: **passed**.
- `git diff --check`: **passed**; Git emitted only the repository's LF-to-CRLF working-copy warnings.
