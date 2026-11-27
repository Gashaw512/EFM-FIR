# MVP1 Final Stabilization and UAT Readiness

**Date:** 27 November 2026  
**Branch:** `feature/efm-intelligence-platform-foundation`  
**Starting commit:** `d5e1ab7` (`Finasilise the MVP`)  
**Disposition:** **MVP1 NOT ACCEPTED — FIXES OR TESTS REMAIN**

## Findings verified before the changes

- The working tree was clean at the starting commit. No user edits were overwritten.
- `start-demo.ps1` treated Ollama/model and memory preflight failures as fatal startup errors, despite the backend's deterministic fallback.
- Local AI inference already enforced a 2 GiB available-memory threshold, but there was no frontend administrator control. Configuration presence could be mistaken for effective availability.
- The five existing roles and `system.health.manage` permission already provide an explicit System Administrator boundary; no permission catalog or role change was needed.
- Demo scripts imported `.env.demo` into their caller's PowerShell process. Existing setup restored only a subset of environment variables.
- The repository's UAT manual is a historical inventory for `wb-froud-vm1`, commit `735ef88b...`, and explicitly says it is a procedure, not evidence of deployment. `DEPLOYMENT_READINESS.md` says production deployment is not approved and contains stale migration facts. Neither document proves the current UAT host, approved database, backup, release slot, or rollback state.

## Changes made

- Added server-side AI requested-state storage using one fixed, administrator-configured state file, atomic replacement, and a restrictive POSIX file mode. Every worker reads the same state; the browser cannot select a path or provide commands.
- Added `PUT /api/intelligence-demo/ai-runtime`, protected by the existing `system.health.manage` permission and isolated synthetic-demo runtime guard. Accepted changes use the existing audit log. Enabling is rejected unless memory is verifiable and at least 2 GiB is available, Ollama uses loopback, its API responds, and the configured model exists. Disable remains available without model/memory preflight. No database migration was added.
- Changed AI status to report the requested setting separately from its effective state. Provider health is not queried when memory is below threshold, and inference remains guarded independently at request time.
- Added a System Administrator-only control on the existing Intelligence page. It reads server state, refreshes after change/reload, presents memory/provider/model states, and shows backend error messages. It does not store privileged settings in browser storage.
- Changed demo startup/setup so unavailable or unverified AI does not prevent the synthetic EFM-FIR application from starting. Low memory still blocks AI. Startup prints only profile, database name, requested state, effective state, and safe diagnostic message.
- Demo PowerShell scripts now restore imported environment values. Demo AI state is kept outside the repository under the current Windows user's local application data and is passed only to the demo process. Setup does not download a model or alter the existing normal database. Process shutdown continues to stop only positively identified processes started by the demo.
- The repository provides Windows demo helpers but no Linux local startup/stop helper scripts. No Linux service configuration was changed; the existing UAT/systemd deployment procedure remains subject to current target, database, backup, and release verification.
- Updated the local run and troubleshooting documentation with the distinction between normal local configuration (`backend/.env`, previously used for `efm_fir_ap`) and synthetic demo configuration (`.env.demo`, guarded to loopback `efm_fir_demo`).

## AI control and memory guard

The control is visible only to a user whose backend-authenticated permission set contains `system.health.manage` (currently the System Administrator role). The endpoint independently enforces the same permission; a frontend change cannot grant access. The state file is shared across workers and survives process restart. Its demo-specific path is under `%LOCALAPPDATA%\EFM-FIR\demo-ai-runtime.json`; no Ollama endpoint or secret is returned to the browser.

The 2 GiB free-memory threshold was preserved. Unit tests cover unknown memory, insufficient memory, no provider contact below the threshold, enable rejection without state/audit mutation, and disable without preflight. This execution could not read Windows hardware inventory in the sandbox. The user previously reported approximately 0.9 GiB available; that value was not remeasured in this run. No live model inference or model-quality evaluation was attempted here.

## Database selection and data protection

- No PostgreSQL connection, migration, seed, or business-record query was made in this task.
- Local `efm_fir_ap` was not altered or connected to.
- Synthetic `efm_fir_demo` was not connected to or altered. The demo configuration guard was exercised as a configuration-only check; it parsed the guarded URL and performed no connection.
- Demo startup explicitly loads the demo environment, checks the loopback database identity, and restores the caller's previous environment after startup. The PowerShell environment-selection test passed with marker values and did not connect to a database.

Normal local return procedure: stop only demo-owned processes with `\.\stop-demo.ps1`; close shells left by an older script version; open fresh PowerShell windows; start backend with the normal `backend/.env` command and frontend with Vite. Do not run demo setup/migrations/seeding against `efm_fir_ap`. Detailed commands are in [Local Setup and Run Guide](LOCAL_SETUP_AND_RUN_GUIDE.md).

## Verification

| Check | Result |
|---|---|
| Focused intelligence API/unit suite | **92 passed, 0 failed**, one upstream Starlette/httpx deprecation warning. Synthetic data and audit-session doubles only. |
| Entire safe `tests/unit` suite | **97 passed, 0 failed**, one upstream Starlette/httpx deprecation warning. Root destructive DB fixture was excluded with `--confcutdir=tests/unit`; no DB connection. |
| Python compilation of changed backend modules/tests | Passed. |
| TypeScript and frontend production build (`npm run build`) | Passed: `tsc -b`, Vite transformed 2,311 modules. First sandbox run hit esbuild `spawn EPERM`; rerun with approved execution succeeded. |
| PowerShell parser | Passed for `start-demo.ps1`, `stop-demo.ps1`, `setup-demo.ps1`, `check-demo.ps1`, `verify-ai-demo.ps1`, and `scripts/Demo.Common.ps1`. |
| PowerShell demo configuration isolation | Passed: configuration-only guard identified `efm_fir_demo`; a prior normal-profile environment was restored. No DB connection. |
| `git diff --check` | Passed after the final source and documentation changes (Git printed only LF-to-CRLF working-copy notices). |
| Browser role/UI acceptance | Not verified; no authenticated browser session was exercised. |
| Local live Ollama status/inference | Not verified in this task; hardware inventory was inaccessible and no model request was made. |
| Normal/demo DB connection, account login, startup/shutdown against running services | Not verified; no database or application service was started or stopped. |

The first targeted pytest attempt used an intentionally inert URL whose database name did not satisfy the demo guard, so collection stopped before tests. The corrected run used the required `efm_fir_demo` URL but no connection. An initial test run also exposed pytest temporary-directory access restrictions in the host; tests were adjusted to create and clean test-only state files inside the workspace. Those files were removed by their fixture.

## UAT deployment decision

**No UAT deployment was performed.** The target could not be positively confirmed from a current server inventory or authorized change record. The approved UAT database identity, backup completion/restore verification, release identifier, and rollback readiness were unavailable. The available manual is historical and targets old commit `735ef88b...` on `wb-froud-vm1`; it cannot establish present authorization or database identity. No server, UAT database, production service, DNS, or credential was accessed or changed.

Before a deployment can be authorized, the release owner and IT/database operations must provide: the currently approved UAT host and service account; positive UAT database identity and runtime/migration roles; approved change reference; verified encrypted backup and restore/rollback plan; release tag/commit and migration review; and a maintenance/test window. Do not use `efm_fir_ap` or `efm_fir_demo` as a presumed UAT target.

## Files changed

- `backend/app/core/config.py`
- `backend/app/services/ai_runtime_control.py` (new)
- `backend/app/services/local_ai.py`
- `backend/app/services/intelligence_runtime.py`
- `backend/app/api/intelligence_demo.py`
- `backend/tests/unit/test_intelligence_demo.py`
- `frontend/src/pages/EfmIntelligence.tsx`
- `start-demo.ps1`, `setup-demo.ps1`, `check-demo.ps1`, `stop-demo.ps1`, `verify-ai-demo.ps1`
- `scripts/Demo.Common.ps1`
- `docs/efm-intelligence-agent/LOCAL_SETUP_AND_RUN_GUIDE.md`
- `docs/efm-intelligence-agent/DEMO_TROUBLESHOOTING.md`
- `PHASE_STATUS.md`
- `docs/efm-intelligence-agent/README.md`
- This report.

No migration, role, permission catalog, production configuration, database, or deployment change was made. No commit or push was made.

## Remaining acceptance gaps

Authenticated browser operation, System Administrator versus non-admin rendering in a real login, AI enable/disable over a running application, actual low-memory status on this host, actual Ollama inference, PostgreSQL-backed login, and full local start/stop against a verified disposable database remain unverified. UAT deployment is blocked by external target/backup/change approval prerequisites. This is not a production-readiness statement.
