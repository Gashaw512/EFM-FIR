# EFM-FIR Baseline Verification

**Date:** 6 November 2026  
**Baseline:** Phase 2 repository state with the assessment and roadmap documents present.  
**Scope:** Verify existing backend behavior, migration heads, and frontend production build before Phase 3 design. No application code, schema, or migration was changed.

## Results

| Check | Result | Evidence / notes |
|---|---|---|
| `AGENTS.md`, `TECHNICAL_AUDIT.md`, `DEVELOPMENT_ROADMAP.md` review | Passed | Reviewed repository rules, verified-scope claims, risks, phase sequencing, and safety gates. The plan retains the current stack and requires synthetic tests and forward-only migrations. |
| Existing application database migration status | Passed | Read-only `alembic current`: `0002 (head)`. No migration was applied. |
| Dedicated test database migration status | Passed | After the test run, read-only `alembic current` against the isolated test database also returned `0002 (head)`. |
| Backend test suite | Passed | `43 passed` in 21.97 seconds using `backend/.venv/Scripts/pytest.exe -q`. The target was a newly initialized temporary PostgreSQL 18 cluster and a newly created `efm_fir_test` database at `127.0.0.1:54329`, separate from the development server/database. |
| Authentication coverage | Passed | Existing suite includes `backend/tests/test_auth.py`: Argon2id, login, `/me`, case normalization, generic failed-login response, inactive users, audit redaction, malformed/expired/forged tokens, logout revocation, and deactivated-user token rejection. |
| User permissions / backend RBAC coverage | Passed for current matrix | `backend/tests/test_rbac.py` checks anonymous denial, role-based endpoint allow/deny behavior, permissions returned by `/me`, selected sensitive permission holders, and idempotent RBAC synchronization. This verifies the current matrix, not the proposed administrator oversight behavior. |
| Administrator bootstrap | Passed | `backend/tests/test_bootstrap_admin.py` verifies first administrator creation/login, refusal to create a second by default, explicit additional-admin behavior, weak-password rejection, and that bootstrap audit records do not contain the password. |
| Frontend production build | Passed | `npm run build`: TypeScript compilation and Vite production bundle succeeded. Output JS chunk is 787.40 kB minified (232.44 kB gzip), triggering Vite's existing >500 kB chunk warning. |

## Test database safety

The usual test endpoint `localhost:54329` was not running, and no `TEST_DATABASE_URL` was configured. PostgreSQL on port 5432 was reachable, but password authentication failed; it was not used for destructive tests. To avoid any interaction with the configured development database, a new isolated PostgreSQL cluster was initialized under the operating-system temporary directory, started on port 54329, and given a new empty `efm_fir_test` database. `TEST_DATABASE_URL` was set only for the pytest process and removed afterward.

`backend/tests/conftest.py` issues `DROP SCHEMA public CASCADE` at session setup. The isolated database's `public` schema was empty at that point, so no tables or existing records were dropped. Alembic then created the schema and migrations; the tests used synthetic data. The temporary server was stopped after verification. The temporary cluster files were left in place; they are outside the repository and are not connected to a running server.

No existing migrations were edited or applied to the configured application database. The test database was created solely for this verification.

## Warnings and limits

- Pytest reported a Starlette `TestClient` / `httpx` deprecation warning.
- Pytest could not write its optional `.pytest_cache` node-id cache due to a Windows access-denied error. Test execution still completed successfully.
- The frontend build passed, but the large JavaScript chunk warning remains. There is no frontend test runner or frontend automated test suite in the repository.
- The first sandboxed frontend build attempt failed because esbuild could not spawn its local service (`EPERM`). The same build was rerun with process-spawn permission and passed.
- Authentication, RBAC, and bootstrap were verified through the existing FastAPI test suite; no separate browser-driven or deployed-server login test was performed.
- Existing RBAC tests confirm that System Administrator currently lacks `incident.view`. The required administrator oversight visibility is a known design gap, not a passing requirement.
- No crypto implementation, real-data review, production deployment, or security certification was performed. Continue to use synthetic data only.

## Conclusion

The current Phase 2 baseline passes its 43 backend tests and frontend production build. Both the configured application database and isolated test database report Alembic revision `0002 (head)`. Existing migrations and application source remain unchanged. The system is still not ready for real banking data; see [TECHNICAL_AUDIT.md](TECHNICAL_AUDIT.md) and the proposed [PHASE_3_DESIGN.md](PHASE_3_DESIGN.md).
