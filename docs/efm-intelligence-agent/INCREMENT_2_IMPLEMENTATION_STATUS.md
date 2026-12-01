# Increment 2 — Initial Productization Status

**Branch:** `feature/efm-intelligence-platform-foundation`  
**Environment:** Synthetic/local demonstration only  
**Implementation status:** A limited, verified productization slice. The broad Increment 2 request is not complete, and this document does not imply business, Information Security, or deployment approval.

## Source-based assessment before changes

The existing application is a React/FastAPI modular monolith with the existing JWT/RBAC and PostgreSQL/Alembic architecture. `/efm-intelligence` was a single page with Assistant, Fraud Analytics, process-local Coordination, Management Reports, and synthetic monitoring-report import. Analytics read a fixed synthetic confirmed-incident fixture. Ollama was called directly by `local_ai.py`, with environment-backed configuration. Coordination requests were process-local and had no employee assignment or department membership model. Existing permissions did not include Intelligence administration or department-object scope. No intelligence configuration/version, model registry/evaluation, training, or knowledge-document tables/routes were present.

This means configuration writes and durable interdepartmental workflows cannot safely be obtained by reusing generic incident edit/review or user-admin rights. A durable workflow requires new authorization semantics and database migration, but no independently verified disposable PostgreSQL test service was available for a safe migration exercise in this increment.

## Implemented and tested

| Capability | Classification | What changed / evidence |
|---|---|---|
| Deployment profile and source disclosure | Implemented and tested | New runtime policy derives environment/profile from trusted backend settings. The public API reports the selected profile and source without exposing secrets. Synthetic Intelligence APIs return not-found outside explicit demo mode. Unit tests verify the derivation and fail-closed gate. |
| Capability registry | Implemented and tested | New small typed registry describes existing synthetic analytics, source, allowed filters, evidence and current permission requirements. Metadata is filtered using the current authenticated user’s permission set and demonstration profile. The model proposal is rejected if the capability is not in that filtered allowlist. |
| Ollama provider boundary | Implemented and tested (mocked transport) | Existing local Ollama call is wrapped by a server-side adapter interface. Health reports availability, configured model digest prefix and health latency; generation has a one-request concurrency gate and existing timeout. No provider credentials or URL are returned. Test uses a fake transport; it is not a live Ollama test. |
| Intelligence overview | Implemented but not fully tested | Added backend-fed overview metrics, reporting period, source/profile, coordination snapshot and permission-filtered capability list. Navigation is clearer and labels distinguish the assistant, historical analysis, reports and synthetic import. Frontend production build passed; authenticated browser and responsive visual tests were not run. |
| Increment 1 context/orchestration | Implemented and tested with mocked provider | Existing owner-scoped, bounded ephemeral context and orchestration remain intact. Regression suite still passes. No live follow-up inference occurred. |
| Synthetic coordination | Existing partial demonstration only | No durable storage or department-based access was added. Existing process memory resets with backend restart and has no assignee identity or department membership. It is not suitable as operational coordination. |
| Admin configuration | Not implemented | No new admin UI/API, configuration write, versioning, approval, or rollback was added because current RBAC does not define a separate intelligence governance permission and these changes require an approved owner/approval model. |
| Model lifecycle/training | Designed only / not implemented | Provider health is present. No model registry, evaluation runs, activation/rollback, dataset approval, training execution, or fine-tuning is implemented. No training was claimed. |
| Durable coordination and SLA/escalation | Not implemented | Requires explicit business decisions for departments, memberships, ownership, SLA calendars, reminders/escalation and closure separation. No schema migration was created or run. |
| Document retrieval/RAG and production sources | Not implemented | No live EFM database retrieval or approved knowledge retrieval; Clari5 integration remains excluded by repository guidance. |

## Runtime policy

The policy is server-derived and has no user-facing toggle. With `EFM_DEMO_MODE=true`, the application selects the isolated demonstration profile and synthetic source; the existing settings/database guard still constrains demo operation. With demo mode off, Intelligence demo endpoints are disabled. Other environment labels are surfaced as `development_synthetic`, `controlled_uat`, `production`, or `unclassified`; those labels do not activate data sources. This deliberately does not implement a switch that could turn synthetic data into operational data. Future non-demo profiles need separately approved application-service data access and permissions before activation.

## Security and data changes

- Existing authentication and role grants are unchanged.
- Backend endpoint permission checks remain in place; the UI overview filters capabilities by the caller’s existing permissions.
- The model receives the capability list from that permission-filtered request path; deterministic Python remains authoritative for results and citations.
- Ollama stays server-side and loopback-only through existing endpoint validation; no browser call or new external provider is introduced.
- No database schema, migration, incident record, deployment configuration, Clari5 integration, or production/UAT connection changed.

## Verification performed

- Focused backend unit/API tests with destructive parent database fixture excluded: **58 passed, 0 failed**, one upstream Starlette/httpx deprecation warning. No PostgreSQL connection occurred.
- Python compilation: passed for changed backend services/router/tests.
- Frontend `npm run build`: passed, including TypeScript project checks and Vite production build. The sandbox initially denied esbuild process spawning (`EPERM`); the same build was rerun with approved elevated execution and passed.
- `git diff --check`: recorded after final edits in the completion report.
- Not performed: full backend suite, database integration, migrations, live Ollama evaluation, authenticated browser walkthrough, role-by-role visual verification, model licensing approval, or deployment test.

## Decisions before the next work

1. Approve department directory and user-to-department membership authority.
2. Approve coordination creation, assignment/reassignment, response, review, escalation, closure/reopen, SLA calendar, and segregation-of-duties rules.
3. Approve separate intelligence configuration/model-governance authority rather than reusing user or reference-data administration privileges.
4. Approve model artifact/version evidence, evaluation thresholds, operator, rollback policy, and any training data classification/approval process.
5. Approve conversation retention/privacy and whether process-local context may ever become durable.
6. Provision and independently verify disposable PostgreSQL for migration and integration testing before durable workflow changes.
7. Keep all non-synthetic sources disabled until an approved retrieval authorization model exists.

## Recommended next increment

Complete an authenticated role matrix and coordination business decisions first. Then implement durable coordination as a separate backend/domain increment with forward-only migrations, department/object authorization, audit history, and database-backed integration tests against a verified disposable PostgreSQL instance. Do not mix that work with model training or production source retrieval.
