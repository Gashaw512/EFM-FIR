# EFM Intelligence Platform Foundation — Baseline Audit

**Audit branch:** `feature/efm-intelligence-platform-foundation`  
**Audited commit:** `aca15bbb341e819d93f7587d00d1afe20a7da6b4`  
**Audit date:** 27 November 2026  
**Scope:** Source and documentation review only. No application behavior, schema, deployment, database, model, or permissions were changed.

## Executive summary

The baseline is an integrated **synthetic demonstration** inside the existing React/FastAPI application. It has a working-shaped assistant API and UI, deterministic analysis over a fixed fixture, optional loopback Ollama interpretation/explanation, management report generation, synthetic monitoring-report import, and process-local coordination. It is not yet a persistent or production intelligence platform. In particular, it does not retrieve incidents from the application database, persist conversations or coordination requests, provide document retrieval, or support configurable model/prompt administration.

The safest foundation is incremental: first introduce typed conversation context and a capability boundary while retaining fixture-only data and current permissions; then make provider and prompt configuration explicit and testable; only after business, privacy, role, retention, and infrastructure approvals should persistence or non-synthetic retrieval be considered. Do not loosen the demo database, loopback, authorization, or no-direct-model-database-access boundaries to accelerate this work.

## Findings and evidence

Labels below distinguish code evidence from project statements. “Verified in source” means inspected in this checkout, not runtime tested.

| Area | Finding | Classification |
|---|---|---|
| Repository baseline | The requested feature branch is checked out at the exact supplied commit. The worktree had no tracked or untracked changes when inspected (Git emitted access warnings for old pytest cache directories). | Verified in source / Git metadata |
| Stack and route | Existing React/TypeScript/Vite frontend and FastAPI backend remain in place. `/efm-intelligence` is a protected frontend route; `/api/intelligence-demo/*` is registered by the existing API application. | Verified in source |
| Authentication/RBAC | The API uses the existing JWT `AuthContext`; query/status/report/coordination handlers check existing permission strings. The frontend also gates presentation, but backend checks are the enforcement point. No new role or grant is part of this baseline. | Verified in source |
| Synthetic isolation | The app has explicit demo mode and a strict loopback `efm_fir_demo` database guard. Demo middleware restricts API access to loopback and limits exposed API roots. AI is enabled only for demo mode, Ollama, and loopback URLs. | Verified in source |
| Assistant flow | The query endpoint loads a user-scoped conversation from an in-process store, optionally sends current question and recent context to `local_ai`, validates a typed allow-listed plan, runs Python fixture analytics, then optionally summarizes minimized findings. The actual evidence/counts and references are produced by Python. | Verified in source |
| Context handling | Conversation storage is bounded, process-local, user-scoped, expires after 30 minutes idle, and retains up to six recent turns. Passing history to the model is still primarily controlled by `looks_like_followup()` regular-expression cues. There is no typed active scope, objective, filter state, or clarification state. | Verified in source |
| Data sources | Analytics read `EFM_SYNTHETIC_RECORDS`, a source-defined fictional fixture. Current endpoint code does not retrieve live incident, party, victim, indicator, or report data from PostgreSQL. | Verified in source |
| Ollama | `local_ai.py` directly implements Ollama HTTP calls and plan/summarization checks; no provider adapter abstraction is present. Model/config are loaded through environment settings and `intelligence_demo.json`; the latter validates a fixed key set. | Verified in source |
| Persistence | Existing migrations end at `0008`; inspected models contain no conversation, coordination, knowledge-document, AI configuration-version, or evaluation/feedback entities. Conversations and coordination are in process memory, so they do not survive restart and are not multi-worker shared. | Verified in source |
| Coordination | Synthetic request creation, transition, response, clarification, reassignment, review, close/reopen, and escalation-draft endpoints exist. The workflow uses a fixed in-code demo store and department values; it has no durable task ownership, employee directory/assignment, or operational SLA service. | Verified in source |
| Knowledge/RAG | No knowledge ingestion or retrieval service/model/migration was found in the inspected source map. Policy retrieval remains a proposal, not an implemented capability. | Verified in source |
| Deployment | The repository contains Windows local demo scripts. The targeted search found no Linux systemd unit or server deployment artifact establishing a production AI service topology. Deployment guides describe future/controlled deployment. | Verified in source; search scope recorded |
| Historical status docs | The extension README still labels status as the earlier prototype branch and contains earlier pre-prototype statements, while later dated sections document Phase D/E and the contextual assistant. Root `PHASE_STATUS.md` is the current consolidated application status. Reports record prior tests, but those results were not re-executed during this audit. | Verified documentation discrepancy |
| Clari5 boundary | This task’s wider vision mentions future approved Clari5 report inputs, while repository `AGENTS.md` currently says EFM-FIR must not integrate with, depend on, or replace Clari5. The synthetic report import is only a parser demonstration and not a live integration. The scope conflict must be resolved by the project owner before any adapter work. | Verified policy conflict / Requires approval |

### Source areas inspected

- `backend/app/api/intelligence_demo.py`, `backend/app/services/intelligence_conversations.py`, `intelligence_workspace.py`, `local_ai.py`, `intelligence_demo_config.py`, `intelligence_demo.py`, and `coordination_demo.py`.
- `backend/app/core/config.py`, `api/deps.py`, `core/permissions.py`, `services/audit.py`, `db/session.py`, `main.py`.
- Current Alembic revision list (`0001`–`0008`), model inventory, and search for conversation/coordination/knowledge/config persistence models.
- `frontend/src/pages/EfmIntelligence.tsx`, `App.tsx`, navigation definitions, and API call sites.
- Current Phase D/E, final demo, AI configuration, known-limitations, and security-result documents, plus root `AGENTS.md`, `TECHNICAL_AUDIT.md`, `PHASE_STATUS.md`, and `DEVELOPMENT_ROADMAP.md`.

## Current request lifecycle

```text
Authenticated React workspace
  → POST /api/intelligence-demo/query
  → existing JWT AuthContext and incident-view/oversight permission check
  → user-scoped process-memory conversation lookup
  → optional Ollama plan request (loopback; constrained JSON schema)
  → plan validation / deterministic fallback
  → Python calculation over fixed confirmed synthetic fixture
  → optional Ollama qualitative summary over minimized findings
  → API response with source, period, generated time, method, and references
  → audit metadata (question and result body are intentionally not stored)
```

This is a bounded hybrid demo, not a general-purpose agent. It has no arbitrary SQL/tool execution path. The query service currently mixes intent dispatch, conversation resolution, AI orchestration, calculation dispatch, response assembly, and audit commit in one API handler; this is the strongest near-term modularity opportunity.

## Gaps and priority

| Priority | Gap | Practical impact |
|---|---|---|
| P0 | Conversation state is process-local and follow-up detection is regex-led. | Context is brittle across turns and cannot be shared across workers/restarts. |
| P0 | Source boundary is fixture-only and report imports are in-memory demo parsing. | No intelligence over authorized operational EFM records; this must remain explicit until scope/security approval. |
| P1 | No typed capability registry with per-capability permissions, input/output contracts, source declarations, and human-approval policy. | New analytical functions risk becoming tangled into the router and may inherit broad permissions. |
| P1 | Ollama is called directly; no provider interface, health lifecycle/concurrency policy, versioned prompt profile, or admin change workflow exists. | Harder to test, configure, and operate consistently. |
| P1 | Coordination is ephemeral, with no user/department ownership model or durable history. | It is a demonstration workflow, not dependable operational assignment management. |
| P2 | No policy/document registry, ACL-aware retrieval, citation lifecycle, evaluation feedback, or model quality dashboard exists. | Institutional knowledge and systematic quality management are unavailable. |
| P2 | Extension documentation has chronological status conflicts and numerous overlapping guides. | Implementers can follow stale setup/status statements. Consolidation needs a full link/content audit before archival. |
| P2 | Linux deployment profile, service identity, TLS/service authentication, monitoring, backup/recovery, and production operations are not demonstrated by this checkout. | No production deployment readiness claim is supported. |

## Recommended implementation plan

The order below is a proposed engineering sequence, not business or security approval.

### Increment 1 — Context and orchestration foundation (next)

- Preserve the process-local ephemeral mode and current API contract initially.
- Introduce typed internal structures for active objective, selected capability, period, filters, clarification state, and source references.
- Replace regex as the primary follow-up gate with bounded context resolution that proposes a typed plan; deterministically validate changed/new scope against the current question and allow-list.
- Ask a focused clarification when scope cannot be resolved; never inherit filters silently after a topic change.
- Extract orchestration from the API router into an application service with clear stages: authenticate/authorize, resolve context, select capability, validate, execute, validate evidence, explain, audit.
- Add synthetic tests for multi-turn references, topic changes, ambiguity, expiry, user isolation, model outage, invalid plans, and prompt injection. No persistence/migration in this increment.

### Increment 2 — Capability and provider boundaries

- Add a small typed capability registry (not a multi-agent framework) describing schemas, permission, sources, and side-effect class.
- Wrap the existing Ollama integration in a provider interface while retaining Ollama as the sole configured implementation.
- Centralize validated non-secret model/prompt settings. Keep secrets outside ordinary configuration; retain loopback enforcement for demo mode.
- Add provider timeout, bounded concurrency, health/readiness, safe errors, and response provenance tests.

### Increment 3 — Configuration governance and evaluation

- Define approved configuration owners and permissions before any admin UI or configuration-write API.
- Version prompts/configuration with validation, audit, test-before-activation and rollback only after governance requirements are approved.
- Establish a fixed synthetic evaluation set, answer/citation checks, version tracking, and regression thresholds before upgrading model artifacts.

### Increment 4 — Durable coordination and conversations, gated

- First obtain decisions on conversation content classification, retention, deletion, encryption, audit, and access. Then separately design conversation tables and a forward-only migration.
- Obtain approval for department catalog, department membership/scope, named assignees, SLA calendars, reassignment, clarification, escalation, closure, and reopening semantics before replacing process-local coordination with durable operations.
- Test upgrades only against a verified isolated disposable PostgreSQL database; do not change existing role grants without approval.

### Increment 5 — Approved source and knowledge retrieval, gated

- Resolve the Clari5 boundary conflict first. Start with synthetic data and an approved export adapter only if governance permits; no live credentials or scraping.
- For EFM data, define an application-service read path and record-level authorization before model context is constructed. Do not give the model DB credentials.
- Establish document ownership, classification, version/effective dates, approval, ACL, retention, revocation and citations before building retrieval/indexing.

### Increment 6 — Deployment readiness

- Benchmark inference hardware and concurrency; define separate developer/demo/UAT/production profiles and prove AI kill-switch independence.
- Obtain Information Security, infrastructure, data governance, fraud operations, and change-management approvals; implement private networking/TLS/service identity, monitoring, backup/restore, rollback, incident response and operational ownership only after review.

## Decisions and approvals before later phases

1. **Product boundary:** Does the current standalone EFM-FIR instruction remain controlling, or is an approved read-only Clari5 report integration in scope? This is a direct conflict between repository guidance and the requested target vision.
2. **Data-source scope:** Which EFM records and fields may be used by each existing role, and which exact application services enforce row/field restrictions before retrieval?
3. **Conversation privacy:** Are conversations ephemeral only, or may they be persisted? Decide classification, retention period, user deletion, legal hold, encryption/key custody, support access, and audit metadata.
4. **Coordination operating model:** Approved departments, assignment authority, employee identity source, due-date/SLA rules, response quality/review, escalation triggers, and closure/reopen separation of duties.
5. **Configuration governance:** Who can enable a model, change a prompt/profile/capability, test changes, approve activation, and roll back? Existing System Administrator must not receive data access by implication.
6. **Knowledge sources:** Approved document owners, versions, access policy, retention, ingestion approval, and source citation requirements.
7. **Model governance:** Exact artifact provenance/checksum, licensing acceptance, hardware, quality thresholds, languages, update cadence, and operator responsibilities.
8. **Operational target:** Supported deployment profiles, inference host, networking, service identity, observability, recovery targets, and AI disablement procedure.
9. **Performance measures:** Baseline and pilot owners for retrieval time, report preparation, supported-claim and citation accuracy, coordination turnaround/on-time completion, adoption, and satisfaction.

## Verification boundary

This was a repository inspection, not runtime or security certification. No tests, database connections, migrations, model downloads, browser tests, deployment commands, or production/UAT access were performed for this report. Prior test and inference outcomes remain documented in their dated reports and are not re-asserted as freshly executed here.

