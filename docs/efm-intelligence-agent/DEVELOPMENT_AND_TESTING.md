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

Do not run the normal full backend suite unless its configured PostgreSQL database has been independently verified as disposable and synthetic. A database name alone is not proof of isolation.

## Frontend validation

The current page sends a conversation UUID, shows prior turns, handles clarification, supports clearing a conversation, and now renders the server-provided overview/profile/capability metadata. From `frontend`:

```powershell
npm run build
```

The production build runs TypeScript project checks and Vite compilation. A build does not verify authenticated browser behavior, model quality, or role behavior at runtime.

## Evidence record for this increment

- Backend focused suite: **58 passed, 0 failed** using the safe command above; one Starlette/httpx deprecation warning was reported.
- PostgreSQL: not connected; no migration or database-backed test was run.
- Live Ollama/contextual follow-up: not run in this verification. The contextual interpreter tests mock the provider.
- Frontend `npm run build`: **passed** (TypeScript project build and Vite production bundle). The first sandbox run was blocked when esbuild could not spawn (`EPERM`); the same build passed when rerun with approved elevated execution.
- Python compilation for the changed backend modules and focused test module: **passed**.
- `git diff --check`: **passed**; Git emitted only the repository's LF-to-CRLF working-copy warnings.
