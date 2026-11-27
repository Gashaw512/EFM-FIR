# EFM Intelligence Increment 3 implementation status

**Status:** P0 workspace and a bounded P1 analytical-planning slice implemented on `feature/efm-intelligence-platform-foundation`. This is synthetic-only development functionality, not a production banking intelligence service.

## Implemented

### Intelligence-first product experience

- The workspace opens on the natural-language Intelligence page for users with the existing incident-view or oversight permission.
- The main workspace navigation is reduced to Intelligence, Historical Analysis, Department Coordination, and Reports & Briefings. Synthetic report import remains available within Reports & Briefings.
- The ordinary landing experience no longer foregrounds operating-profile internals or the full technical capability catalogue. Existing synthetic-data disclosure, model/fallback state, source/method details, evidence, and runtime fail-closed behavior remain.
- Existing backend permissions still control which workspace destinations are presented. No role or permission grants were changed.

### Multi-operation analytical orchestration

- The contextual model plan can contain up to six unique, ordered existing analytics operations.
- The first operation must match the primary typed plan. All operations must use the same filters and reporting periods, belong to the caller's permission-filtered capability set, and have a cue in the current request (with a narrow exception for the active capability in a validated follow-up).
- Unsupported, duplicate, inconsistent, unrequested, or over-limit operations are rejected before execution.
- Python executes each accepted operation independently against the existing fixed synthetic fixture. The API returns a result per operation with period, facts, calculation, interpretation, source, and permission-scoped citations. Currency calculations remain separate.
- The local model receives minimized qualitative findings for wording only. Numeric values and record references remain in verified Python results; the existing explanation validation can reject model output and preserve the deterministic answer.
- Relative windows such as “over the last six months” support bounded numeric and common number-word expressions. Python resolves the calendar interval; model dates must match the resolved interval. Deterministic fallback also uses the resolved window.

## Not implemented in this increment

- A server-side administrator configuration UI/API, settings versioning, approval, or audit history.
- Any model registry, prompt management screen, evaluation dataset registry, training/fine-tuning, approval, activation, or rollback lifecycle.
- Durable departmental coordination, department membership/object authorization, named employee ownership, reminders, or SLA policies. Existing coordination remains process-local synthetic demonstration behavior and resets on backend restart.
- Live EFM-FIR retrieval, institutional document retrieval, Clari5 integration, live data, similarity search, or a production semantic/query engine.
- Production runtime approval or operational certification. No live Ollama model quality, inference, or browser-session test was performed for this increment.

## Verification

- Focused synthetic backend/API suite: **63 passed, 0 failed**, with one Starlette/httpx deprecation warning. Tests were run with the destructive parent database fixture excluded; no database connection occurred.
- Python compilation for changed backend services and the focused test module: passed.
- Frontend `npm run build`: passed, including TypeScript project checks and Vite production bundle. The first build identified use of a string API newer than the configured TypeScript target; it was corrected. Vite/esbuild required an approved rerun outside the restricted process-spawn sandbox after `EPERM`.
- `git diff --check`: passed after final code and documentation edits; Git emitted only line-ending normalization notices.
- Not performed: full backend suite, PostgreSQL migration/integration tests, authenticated browser walkthrough, responsive browser verification, real Ollama question planning, model quality/latency evaluation, or production/UAT testing.

## Security and data boundary

No database schema, migration, user/role assignment, permission grant, production configuration, production data, Clari5 access, external AI endpoint, or deployment was changed. AI capability selection is still validated against server-provided permissions; model output is not executable. This remains restricted to the existing synthetic demonstration profile.

## Recommended next safe increment

After business, IAM, and Information Security approval, design/version the server-side settings and model-governance permissions. Handle durable coordination as a separate domain/migration increment only after department ownership, reassignment, review, closure, due-date, escalation, retention, and segregation-of-duties decisions are approved and a disposable PostgreSQL test environment is independently verified.
