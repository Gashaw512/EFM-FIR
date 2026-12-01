# EFM Intelligence Agent — Phase 2 Architecture Validation

**Status:** Documentation and architecture proposal only. No application implementation or approval is implied.
**Assessment date:** 26 November 2026
**Repository branch:** `docs/efm-intelligence-agent-assessment`

## 1. Purpose and evidence labels

This second-stage review validates the proposed capabilities against the checked-in EFM-FIR source and prior assessment documents. It does not authorize code, migrations, AI model installation, production data access, permission changes, deployment, or a merge to `master`.

Every material statement uses one of these labels:

- **SOURCE VERIFIED** — visible in the repository implementation inspected for this review; not proof of what is currently deployed.
- **DOCUMENTED / NOT RUNTIME VERIFIED** — stated in existing project documentation; not exercised against a running environment in this phase.
- **PROPOSED DESIGN** — target behavior recommended here, not implemented.
- **EFM / MANAGEMENT APPROVAL** — business definition or operating policy must be approved by the bank.
- **IT / INFORMATION SECURITY APPROVAL** — technical, data, model, infrastructure, privacy, or security decision must be approved by the accountable bank function.

The public repository is directly accessible without authentication at the time of this review. **SOURCE VERIFIED (external repository visibility check).** This is a separate, urgent security-governance workstream: confirm whether public visibility is intentional, review commit history and artifacts using an approved secret-scanning process, assess whether any confidential material was ever committed, and follow the bank's incident and credential-rotation process if exposure is found. This review did not inspect `.env` files, secret values, or production data and does not assert that a secret has leaked. **IT / INFORMATION SECURITY APPROVAL.**

## 2. Executive recommendation

Treat the requested outcome as three cooperating capabilities with separate permission boundaries and release gates:

1. **EFM Intelligence Agent:** advisory, source-cited retrieval and drafting. Begin read-only with synthetic data. Never decide, update, assign, approve, communicate, escalate, or close.
2. **EFM Departmental Coordination Engine:** deterministic incident-linked work requests, assignment, response, clarification, follow-up, escalation, and closure workflow. It is a business workflow capability, not an AI feature. It needs its own approved business process and department-level access model.
3. **Historical Fraud Intelligence:** deterministic reporting and explainable retrieval/comparison of historical records. Similarity and trends describe recorded data and must not be represented as proof, causation, guilt, or confirmed patterns.

Keep all three behind the existing React → FastAPI → PostgreSQL architecture. Reuse current identity, incident references, approved authorization mechanisms, audit patterns, and existing incident/profile relationships where appropriate. Do not grant the model direct database access. Do not expose inference to the browser. Do not connect to or replace Clari5.

**Recommended pilot:** first run a bounded, non-production feasibility pilot on synthetic data: (a) a deterministic, read-only incident count/category query; (b) one approved synthetic policy document with citations; (c) source authorization denial tests for all five existing roles; and (d) one coordination workflow tabletop / clickable process validation, without implementing tickets or sending messages. Build the coordination engine as a separate approved workstream after EFM signs its lifecycle and department access rules. This avoids making an AI pilot a prerequisite for operational task assignment.

**Current decision:** continue documentation and approval workshops. No production records, real customer information, live model, or live department participants should enter a pilot until EFM, data owners, IT, and Information Security have separately approved the scope and environment.

## 3. Validated current state

| Area | Finding | Classification |
|---|---|---|
| Application stack | React/TypeScript/Vite, FastAPI, SQLAlchemy 2, PostgreSQL, Alembic, and Pydantic are in the repository. | SOURCE VERIFIED |
| Authentication | API dependencies validate bearer identity, active-user state/revocation, then resolve permissions server-side. | SOURCE VERIFIED |
| Roles | The five existing roles are System Administrator, EFM Manager, EFM Supervisor, EFM Officer, and Read-Only EFM User. | SOURCE VERIFIED |
| Department authorization | No department membership or department-scoped policy is present in the reviewed user/permission model. | SOURCE VERIFIED |
| Incident | The incident model includes a current `is_confirmed_fraud` boolean, workflow status, `investigation_status`, `assigned_officer_id`, `reporting_department`, dates, descriptions, and financial fields. | SOURCE VERIFIED |
| Review and history | Status history and review/confirmation API controls exist. Confirmation is a human-authorized operation; do not infer the business definition from the field name alone. | SOURCE VERIFIED |
| Investigation material | Investigation notes, follow-up date, evidence metadata, and links to entities, victims, indicators, and related incidents exist. Evidence metadata references external storage through `storage_key`; it is not a departmental response workflow. | SOURCE VERIFIED |
| Audit | Audit rows are written by application services. The model documentation states database-level append-only enforcement is not configured. | SOURCE VERIFIED |
| Coordination | A single assigned-officer field and investigation notes are partial scaffolding. The inspected source does not provide a full request/response/clarification/reassignment/due-date/escalation/department-performance lifecycle. | SOURCE VERIFIED |
| AI/RAG | No AI runtime, assistant API, document registry/ACL, embedding index, or AI interaction audit model was found in the inspected source. | SOURCE VERIFIED |
| Deployment state | Repository documentation describes a small shared UAT host and says AI hosting is unapproved; the deployed server was not queried in this documentation phase. | DOCUMENTED / NOT RUNTIME VERIFIED |

### Current role grant snapshot relevant to this design

The following reflects `backend/app/core/permissions.py`; it is not a new or recommended grant. A permission is not proof of record-level scope or masking unless the endpoint/service implements that scope.

| Existing role | Current relevant grants in source | Important boundary / gap |
|---|---|---|
| System Administrator | `incident.oversight.view`, `user.manage`, `reference.manage`, `audit.view`, `system.health.manage` | Oversight is redacted; this role does not automatically receive `incident.view`, victim sensitive, entity sensitive, or investigation write grants. Do not add AI full-record retrieval by assumption. |
| EFM Manager | `incident.view`, `incident.review`, `report.view`, `export.records`, `entity.view`, `entity.review`, `victim.view`, `victim.review`, `indicator.search` | No source-level department scope; manager access should not be expanded to unrestricted ticket or AI sensitive data without approval. |
| EFM Supervisor | Incident view/edit/review, report, entity view/sensitive/create/edit/review, victim view/sensitive/search/create/edit/review, indicator search/create/reveal | Existing broad sensitive-data grants are role-level; ticket scope, own-work separation, and independent reviewer boundaries are not defined by department membership. |
| EFM Officer | Incident view/create/edit, entity view/sensitive/create/edit, victim search/create, indicator search/create | No explicit victim view/sensitive grant; no department-scoped assignment authorization. Do not infer “owner can see all attached data” from incident edit. |
| Read-Only EFM User | `incident.view`, `report.view`, `entity.view` | The role is read-only in the current grant list, but incident permission semantics do not themselves promise field masking. AI summaries must enforce field-level restrictions server-side. |

## 4. Three-capability target architecture

### 4.1 Capability boundaries

| Capability | Primary purpose | Writes permitted | Depends on other capability? | Proposed authority |
|---|---|---|---|---|
| EFM Intelligence Agent | Natural-language retrieval of authorized confirmed incidents; summaries, comparisons, report drafts, approved policy/procedure answers, and knowledge support. | No source-record writes. Drafts remain user-owned and unapproved. | May read approved Historical Fraud Intelligence output and approved Coordination records only after each is implemented and separately authorized. | Existing FastAPI auth + narrow approved AI permissions + source ACL. The LLM is not an authority. |
| Departmental Coordination Engine | Incident-linked action requests and accountable departmental responses. | Yes, through deterministic, validated APIs and approved transitions. | Uses existing incident as parent; does not create a duplicate incident. Independent of AI. | Human actors and explicit backend permissions, department membership, ticket assignment scope, maker-checker/closure rules. |
| Historical Fraud Intelligence | Accurate registry metrics, historical search, comparable records, observed trends and response measures. | No analytical writes; only approved report/audit events. | Can use coordination records after they exist; remains available without AI. | Reviewed parameterized queries, data definitions, record authorization, currency/date rules. |

All capabilities use the existing authenticated application boundary. Separate service modules and permission codes are proposed; new role names are not proposed. Coordination is not generic ticketing: each request is a bounded responsibility tied to an existing incident and bank-approved departmental accountability.

### 4.2 Data-flow control for AI

```mermaid
flowchart LR
  U[EFM user] --> UI[Existing React application]
  UI --> API[FastAPI with current JWT and active-user checks]
  API --> P[Capability permission check]
  P --> S[Server-side scope resolver]
  S --> Q[Parameterized incident / document retrieval]
  Q --> E[Minimized authorized evidence pack with source IDs]
  E --> M[Private local model runtime]
  M --> V[Schema, citation, sensitivity and policy validation]
  V --> A[AI interaction audit metadata]
  V --> API
  T[Coordination Engine] --> API
  H[Historical Fraud Intelligence] --> API
  M -. no database credentials, shell, network tools, or workflow actions .-> M
```

**Required ordering:** authenticate → check capability grant → compute record/document authorization scope → query only permitted rows/fields → minimize/redact → invoke model → validate citations and fields → recheck source authorization before response → audit. Filtering a broad answer after the model has already received restricted records is not acceptable. The model may never construct SQL and have it executed.

### 4.3 Historical fraud and confirmed classification

The source has `is_confirmed_fraud`, but source code alone does not settle who can set it, what evidence qualifies, how historical imports are treated, whether “confirmed” can be reversed, or which statuses are eligible for reporting. **EFM / MANAGEMENT APPROVAL.**

For a first pilot, use synthetic rows whose confirmation state is explicitly set by the fixture. For any later bank data pilot, define “confirmed” in the approved data dictionary and limit the query universe to records explicitly authorized under that definition. Do not treat `investigation_status`, a status label, an association, a Clari5 alert, or an AI classification as confirmation.

## 5. Functional requirements and workflow

### 5.1 EFM Intelligence Agent (proposed)

1. Answer only supported request types: retrieval, source-grounded summaries, structured comparisons, deterministic report drafts, and approved knowledge-document Q&A.
2. Return an “as of” timestamp, query scope, definitions, record count/denominator where relevant, and citations to incident reference or document title/version/section.
3. Keep currency groups separate; use deterministic code for sums, counts, date boundaries, rates, and trend statistics.
4. Return abstention/clarification when source coverage is incomplete, status semantics are ambiguous, references conflict, or evidence is insufficient.
5. Label generated prose as a draft/advisory summary. Human review is required before use in a formal report or communication.
6. No automated fraud confirmation/reversal, risk score, guilt conclusion, data update, assignment, message, escalation, closure, or external integration.
7. Scope retrieval to authorized confirmed incident rows only for this use case; policy documents have independent document ACLs. **The exact row/field allowance requires approval.**

### 5.2 Departmental Coordination Engine (proposed)

**Provisional lifecycle for workshop, not approved statuses:** `Draft → Assigned → In Progress → Submitted for EFM Review → Clarification Requested → Resubmitted → Accepted/Completed → Closed`. `Cancelled` and `Reassigned` should be history events or states only as bank owners decide. This is a discussion model, not a request to add status values before approval.

**Workflow:**

1. An authorized EFM user opens an existing incident and creates a uniquely referenced action request; the parent incident reference is mandatory.
2. EFM selects the accountable department, optionally identifies a department coordinator and named responder, states required action/deliverable, priority, due date, and any permitted supporting references.
3. Department coordinator acknowledges/distributes work only within their authorized department scope; individual assignee sees only requests assigned to them or their department as approved.
4. Responders submit a versioned response/findings, control observations, corrective action/recovery recommendations, and approved evidence references.
5. EFM reviewer accepts the response or returns it with a reason and requested clarification. Each cycle is retained.
6. Reassignment records prior/new department or employee, actor, time, reason, and notification result. It never erases the prior assignee or changes incident ownership implicitly.
7. Reminders and overdue/escalation events follow an approved deterministic policy. No auto-reassignment, automatic incident status change, or automatic incident closure. Escalations must be recorded; delivery channel, timing, recipient and holidays/calendar are approval items.
8. Ticket completion does not close or confirm the fraud incident. Incident closure remains its separately authorized workflow.

**EFM / MANAGEMENT APPROVAL:** primary department semantics; who creates/assigns; direct versus coordinator allocation; priorities and SLA calendars; reassignment authority/reasons; acceptable evidence; review/clarification cycles; overdue thresholds/escalation recipients; closure authority; cancellation/reopen rules; delegation/absence; records retention. **IT / INFORMATION SECURITY APPROVAL:** identity source for department/employee, department isolation, attachment repository/scan rules, notification channel, audit retention and external integrations.

### 5.3 Historical Fraud Intelligence (proposed)

- **Structured reports:** deterministic aggregation of approved data definitions. Every chart/table has filters, currency, dates, denominators and underlying-record drill-down when access permits.
- **Similar incidents:** begin with authorized exact/structured filters; optionally evaluate narrative embeddings on explicitly allowed fields. Return the matching dimensions and source references; never infer common actor, ownership, causality or guilt.
- **Observed methods/control gaps:** state frequency in observed registry records and coverage period; use “recurring in records reviewed” rather than “proven pattern.”
- **Department performance:** only after ticket dataset is complete and definitions (assigned/eligible/overdue/paused/reassigned, calendar, denominator) are approved; suppress or contextualize small samples.
- **Periodic reports:** versioned definitions and reproducible filters; no cross-currency sum absent bank-approved exchange rates.

## 6. Access-control proposal

### 6.1 Rules

- Preserve the existing five roles; do not create or grant roles in this phase.
- Reuse current identity/JWT and backend permission dependencies. Frontend visibility is only a convenience.
- Add narrowly scoped permission codes only after approval, e.g. `ai.incident.query`, `ai.knowledge.query`, `ai.draft.create`, `coordination.ticket.create`, `coordination.ticket.assign`, `coordination.ticket.respond`, `coordination.ticket.review`, `coordination.ticket.close`, `intelligence.trend.view`. These are **proposed names, not current permissions**.
- Separate capability permission from object scope: role alone does not expose every incident, ticket, field, document, evidence item, or department.
- Department access must derive from an authoritative, effective-dated bank identity/group source plus explicit ticket scope. There is no current department membership field to reuse.
- System administration must not imply access to investigation content. Audit and infrastructure duties need segregated data access.
- Log sensitive source retrieval and denied scope requests with minimized metadata; do not routinely log prompt or response contents.

### 6.2 Target matrix (recommendation, not grant)

`N` = no access by default; `R` = read if independently authorized; `A` = propose/perform after approval. Every permission below requires management and Information Security sign-off before implementation.

| Existing role | AI: confirmed incident retrieval | AI: approved policy retrieval | AI: draft summary/report | Coordination visibility | Create/assign/reassign | Respond | Review/clarify/accept | Close ticket | Sensitive customer/evidence | Department scope |
|---|---|---|---|---|---|---|---|---|---|---|
| System Administrator | N; redacted oversight only if approved | N unless operationally needed | N | N by default | N | N | N | N | N; no technical-admin bypass | Platform administration only |
| EFM Manager | R within explicit management scope | R by document ACL | A as unapproved draft | R to approved management summaries and authorized tickets | A only if explicitly delegated; no automatic department assignment | N/A unless assigned scope is approved | A for designated review; self-review conflict denied | A only if formally authorized and maker-checker satisfied | Only field permission and business need | EFM oversight; no department data outside scope |
| EFM Supervisor | R within approved EFM supervisory scope | R by document ACL | A as draft | R for assigned EFM workload | A within approved EFM scope | R/A only if also assigned and policy permits | A for work not created/owned by self | A only where approved and independent | Existing grants apply, subject to record-level need | EFM scope; no automatic all-department membership |
| EFM Officer | R for explicitly authorized incidents | R only for approved internal material | A as own draft, subject to scope | R/A for assigned/owned requests | Create request only if authorized; assignment limited by policy | R/A for assigned ticket | N for own request; clarification response allowed | N | Minimum fields for task; no unrelated victim/account data | Explicit assignments only |
| Read-Only EFM User | N or approved masked aggregate only | R only for general approved documents | A only if draft is non-sensitive and approved; default N | Masked aggregate only if approved | N | N | N | N | Masked/default deny | None |

This matrix does **not** map assignments to roles as if approved. EFM must decide whether Manager and Supervisor are separate people and which role owns independent review/closure. If the same person holds both, backend conflict checks must compare the authenticated person across roles, not just role labels. Ticket creator, last editor, assigned responder and reviewer must be stored as person identities so self-review/approval can be denied where required. **EFM / MANAGEMENT APPROVAL.**

### 6.3 Human controls

Maker-checker is required at minimum for review/acceptance of a response created by the same user and for formal incident/ticket closure if policy requires independent closure. User-role administration and audit administration remain separate from investigation conclusions. Temporary coverage must expire automatically and be audited. Emergency privileged access requires approved break-glass process, short expiry, reason, alerting, and retrospective review. These are policy recommendations, not implemented controls.

## 7. Conceptual data model (no migration performed)

Reuse existing `Incident`, `AppUser`, role/permission records, entity/victim/indicator relationships, `EvidenceMetadata`, and audit service only for their established semantics. Keep incident as the parent record. Do not repurpose `InvestigationNote` as a ticket, `IncidentStatusHistory` as ticket history, or `IncidentEntity` as an employee assignment.

| Conceptual entity | Core fields / relationships | Purpose and controls |
|---|---|---|
| `Department` | Bank source ID, display name, active/effective dates, source/version | Mirror or reference approved organizational source; no free-form authoritative department creation by EFM users. |
| `UserDepartmentMembership` | user, department, membership type, effective-from/to, source, approved-by | Department scope; resolve from bank IAM/HR source if available. Access fails closed if membership is stale/unknown. |
| `CoordinationTicket` | ticket ref, incident FK, request type, request/deliverable, priority, due timestamp/calendar, status, created-by, closed-by/time/reason | Incident-linked unit of work; ticket lifecycle independent from incident status. |
| `TicketAssignmentEvent` | ticket, from/to department and user, actor, time, reason, delegation/expiry | Append-only assignment/reassignment history; current assignee can be derived or materialized with consistency rule. |
| `DepartmentResponse` | ticket, version, author, submitted time, response/findings, control gap, root cause, actions/recovery recommendations, status | Preserve every response and clarification version; avoid overwriting prior submissions. |
| `TicketEvidenceLink` | ticket/response, approved evidence object reference, uploader, checksum, classification, malware-scan state | Reference controlled file storage; never public web root. Reuse storage only after ACL and ownership validation. |
| `TicketHistoryEvent` | ticket, actor, event, prior/new state, reason, timestamp, correlation ID | Business-readable transition history; supplemental to security audit. No update/delete in ordinary API. |
| `EscalationRecord` | ticket, policy version, trigger/due time, target, actor/system, channel, delivery outcome, acknowledgement | Deterministic reminders/escalations; no automatic incident transition or assignment. |
| `KnowledgeDocument` | stable ID, title, source locator, version, checksum, owner, classification, effective dates, approval/withdrawal state, retention class | Registry of approved policy/procedure documents and versions. Raw content remains in approved storage. |
| `KnowledgeDocumentPermission` | document version, principal/group/role, allowed operation, effective dates, policy source | Document-level ACL. Do not infer document access from AI permission alone. |
| `KnowledgeChunk/IndexEntry` | document version, chunk ID/location, index/model version, ACL reference, rebuild/delete status | Derived index with source pointer; embeddings inherit classification and ACL. Must support revocation/deletion propagation. |
| `AIInteractionAudit` | actor, request ID, capability, time, permission/policy version, model/artifact hash, prompt-template version, authorized filters/source IDs, citations, outcome, latency/resource fields | Metadata only by default; no raw prompt/response/source text unless separately approved. Protect and retain under policy. |

The application `AuditLog` is currently app-written and not DB-level append-only. **SOURCE VERIFIED.** Assess protected forwarding/immutable retention for high-value AI/ticket events before relying on it as tamper-proof evidence. **IT / INFORMATION SECURITY APPROVAL.**

## 8. Proposed API integration contract

All paths below are illustrative proposal, not current endpoints. Keep API contracts under `/api`, reuse the current auth context, and return generic not-found/denied behavior where existence disclosure is not authorized.

| Proposed route | Purpose | Required enforcement |
|---|---|---|
| `POST /api/intelligence/assistant/query` | Submit bounded natural-language query; return answer, as-of time, validated citations, caveats, and run ID. | Authenticated, AI capability permission, incident/document scope before retrieval, rate/size limits, no write tools. |
| `GET /api/intelligence/assistant/runs/{id}` | Retrieve own or authorized run metadata/result. | Reauthorize actor/scope; no cross-user cache exposure. |
| `GET /api/knowledge/documents` | Search visible approved document metadata. | Document ACL filtering before pagination/counts. |
| `POST /api/incidents/{incident_id}/coordination-tickets` | Create request under existing incident. | Incident view + ticket create, record scope, allowed department and required due-date/description validation. |
| `GET /api/coordination-tickets/{ticket_id}` | Read ticket and permitted response history. | Ticket assignment/department/EFM scope, field/evidence ACL, recheck each linked incident/evidence. |
| `POST /api/coordination-tickets/{id}/assignments` | Assign/reassign with reason. | Assignment permission + actor department scope + valid membership + transition validation. |
| `POST /api/coordination-tickets/{id}/responses` | Submit versioned department response. | Assigned user or approved coordinator; no arbitrary incident access. |
| `POST /api/coordination-tickets/{id}/clarifications` | Return response with reason / requested deliverable. | Independent review authority, self-review check, history event. |
| `POST /api/coordination-tickets/{id}/close` | Complete authorized ticket closure. | Explicit closure permission, allowed state, segregation-of-duties rule, reason and audit. Must not close incident. |
| `GET /api/intelligence/reports/...` | Deterministic historical/department metrics. | Report permission and scoped filters; explicit dates/denominators/currency; drill-down reauthorization. |

Use idempotency keys for create/notification calls, optimistic concurrency for transitions, server-side allowed-state graphs, UTC timestamps plus approved local calendar display, and append-only history. Do not permit clients to set actor IDs, approval IDs, scope, status transition, or system timestamps.

## 9. Local model/runtime feasibility

The comparison below is a shortlist for controlled evaluation, not selection or legal approval. Model card statements do not guarantee performance on Wegagen's English/Amharic banking terminology. Quantized disk/RAM estimates are rough planning ranges derived from parameter count and 4-bit weight size; actual files, KV cache, context, runtime, and concurrent requests materially change requirements.

| Candidate | Publisher/card facts | Indicative operating envelope (not vendor guarantee) | Fit / concerns |
|---|---|---|---|
| Qwen3-14B | 14.8B parameters, 32,768 native context (YaRN up to 131,072), 100+ languages; Apache-2.0 model card. | Q4 weights roughly 8–10 GB on disk; plan 16–24 GB VRAM or 32+ GB RAM for a constrained single-user test, then measure KV cache and concurrency. | Structured-output quality must be evaluated or constrained by the serving runtime. Local/offline use is technically possible with a verified local artifact; evaluate latency on the target hardware. Good first balance; Amharic quality and citation behavior remain unmeasured. |
| Gemma 3 12B IT | Google card states 128K input context for 12B and multilingual support across 140+ languages; Gemma-specific usage terms, not Apache-2.0. | Q4 weights roughly 7–9 GB; plan 16–24 GB VRAM or 32+ GB RAM for evaluation; long context increases memory. | Use runtime-constrained structured output and benchmark it. Local/offline use depends on approved artifact acquisition and acceptance of Gemma terms. The smaller parameter count may reduce resource demand, but actual latency is unverified. Legal/procurement must assess terms and prohibited-use policy; Amharic remains unmeasured. |
| Mistral Small 3.1 24B Instruct | 24B, up to 128K context; Apache-2.0; publisher says quantized version fits one RTX 4090 or 32GB MacBook. Published supported-language list does not name Amharic. | Quantized weights roughly 13–16 GB; plan a 24GB+ GPU or suitable 32GB unified-memory host as a benchmark starting point, with additional context/KV headroom. | Model card claims native JSON output; validate schema adherence in EFM scenarios. Local/offline inference is supported. Larger model/context may cost more latency and memory; benchmark before sizing. Amharic adequacy is uncertain from the listed languages. |

**Runtime options:**

| Runtime | Strength | Control / operational consideration |
|---|---|---|
| Ollama | Simplest local model lifecycle and local HTTP API for a prototype. | Local API requests do not require auth; default local bind is loopback, but `OLLAMA_HOST` can expose it. Keep loopback/private; only the backend service may reach it; pin version/artifacts and disable cloud use. |
| llama.cpp `llama-server` | Lightweight C/C++ CPU/GPU inference, quantized GGUF, schema-constrained JSON and API-compatible endpoints. | Build/artifact compatibility and multi-user throughput need operations tests; bind to loopback/private interface; do not enable web tools or unrestricted CORS. |
| vLLM | GPU-oriented serving and compatible API surface with throughput/concurrency features. | More complex GPU/CUDA operational footprint and model support matrix; use only if measured concurrent workload justifies it; lock exact versions and secure all endpoints. |


**Evaluation method:** use the same synthetic, bank-authored English/Amharic test set; test source-grounded summaries, extraction, abstention, date/currency handling, JSON/schema validity, citation fidelity, prompt injection, p50/p95 latency, throughput, CPU/RAM/VRAM, context degradation, cold start, offline model load, patch/rollback and artifact hash verification. Test quantized and unquantized where feasible. No comparative inference speed or EFM-task quality has been measured in this phase. Do not choose solely on vendor benchmark or popularity. The final model/runtime, acceptable languages, licensing, host and concurrency target require IT/Information Security, Legal/Procurement and EFM approval.

## 10. Threat model, controls, and repository visibility

| Threat / risk | Example impact | Minimum design response | Approval |
|---|---|---|---|
| Public source exposure | Implementation details, environment/deployment patterns or accidentally committed secrets become publicly readable. | Confirm intended visibility now; security-owner review of all current and historical tracked artifacts using approved scanning; remove/rotate via incident process, not merely a new commit; move to bank-controlled private hosting if required. | IT / Information Security / management |
| Broken object authorization | User prompts for incident/ticket outside scope, or guesses IDs. | Authorize before query, scope every join, avoid existence/count leakage, direct-API negative tests, authorize citations and downloads separately. | IT / Information Security |
| Prompt injection | Retrieved incident or policy text instructs model to broaden search or reveal information. | Treat every retrieved/user string as data; no tool, SQL, shell, or outbound access; structured bounded prompt; adversarial tests; output validation. | IT / Information Security |
| Sensitive-data leakage | Victim identifiers/accounts appear in context, answer, embedding, cache or logs. | Exclude by default; existing field permission check before retrieval; minimize/redact; no raw prompt/response logging by default; separate index ACL and encryption. | Data owner / InfoSec |
| Hallucination / automation bias | Draft asserts fraud, amount, responsibility or policy not supported. | Deterministic calculations, source-linked claims, explicit uncertainty, abstention, visible draft label and human review. | EFM |
| Malicious/stale knowledge source | Outdated policy or poisoned document informs staff. | Document owner approval, checksum/version/effective date, quarantine, withdrawal propagation, citation validation. | Document owners / InfoSec |
| Artifact/supply chain | Altered model or vulnerable runtime. | Approved provenance, license inventory, SHA-256/signature, SBOM and scanning, offline acquisition, pinned versions and rollback. | IT / InfoSec / Legal |
| Department data leakage | Employee sees unrelated ticket or evidence through department membership/cache. | Effective-dated IAM membership, ticket assignment ACL, every-read reauthorization, no broad shared cache, membership revocation tests. | IAM / EFM / InfoSec |
| Escalation/notification error | Wrong recipient, premature escalation, sensitive content sent. | Deterministic approved rules; preview and recipient scope; delivery event audit; no AI-sent communications; retry/idempotency. | EFM / IT |
| Audit failure or tampering | Sensitive AI access cannot be reconstructed. | Define fail-closed behavior for consequential actions, protected audit forwarding/retention, monitor gaps and privileged access. | InfoSec / IT |
| Availability/resource exhaustion | Model consumes resources needed by EFM-FIR. | Separate host or capped resources, request limits, queue/concurrency, timeouts, circuit breaker, kill switch; app remains usable without AI. | Infrastructure / IT |

The accessible GitHub page explicitly marks `Gashaw512/EFM-FIR` as **Public**. That exposes the repository to unauthenticated viewing. Whether public hosting is formally authorized is not established by source code. Do not assume that secrets are present or absent. A designated security owner should assess source-history exposure and organizational policy; rotate a credential only if the approved investigation identifies exposure, using the bank's controlled process. **No credential rotation or repository visibility change is performed here.**

## 11. Security and acceptance test strategy

Use synthetic data and a verified isolated non-production stack. No database, live model, UAT server, or production system was accessed for this design.

1. **Authorization:** unauthenticated/expired/revoked session; each of five roles; unauthorized AI capability; denied incident, document, evidence, and ticket; hidden counts and citations; changed/revoked role; direct API bypass; department member removed while request is in flight.
2. **Confirmed-record semantics:** false/null/legacy/imported states, status vs confirmation, date filters, deduplication, permission-scoped aggregates, and source evidence for the approved confirmation decision.
3. **AI integrity:** prompt/indirect injection in English, Amharic, mixed/encoded documents; ask for secrets or out-of-scope incidents; fake citation; unsupported answer; malformed structured output; model timeout; retrieval/audit outage; no SQL/shell/tool execution; no external egress.
4. **Privacy:** inspect context-assembly boundaries, model request capture in a synthetic harness, answer, logs, cache, embedding, index, export, and failure traces for prohibited synthetic identifiers. Test data deletion/revocation propagation.
5. **Coordination lifecycle:** multiple departments on one incident; requester/assignee/respondent/reviewer conflicts; reassign with reason and history; due-date calendar; late response; reminder/escalation policy; clarification cycle; evidence permissions; ticket completion does not close incident; disabled department/employee; retry/idempotency.
6. **Analytics:** deterministic reconciliation, multi-currency separation, time zone/date definitions, denominators, small sample suppression where approved, drill-down authorization and report repeatability.
7. **Operational resilience:** model/runtime failure, PostgreSQL/document/index failure, queue full, audit unavailable, restart, backup restore/index rebuild, kill switch, patch/rollback, resource contention. Verify existing EFM-FIR paths remain functional.
8. **Governance:** model/license/artifact manifest, document ownership approvals, retention and deletion evidence, audit review, named EFM/IT/InfoSec sign-offs, and UAT records.

No implementation tests were run because no implementation was changed. This phase performed source/document inspection and non-destructive repository checks only.

## 12. Decisions and owners

| Decision | Recommended starting position | Accountable approval |
|---|---|---|
| Meaning/evidence for `is_confirmed_fraud`; imported/legacy treatment; reversal history | Publish a data definition and state transition authority before data retrieval. | EFM management / records owner |
| AI data fields and users | Synthetic-only pilot; exclude personal identifiers, evidence files, and unrestricted investigation notes. | EFM + data owner + InfoSec |
| Department directory and identity source | Integrate with a bank-authoritative source; no manually maintained shadow identity if avoidable. | IAM / HR or org-data owner / IT |
| Role-to-AI capability mapping | Keep five roles; approve each narrow permission and field scope individually. | EFM management + InfoSec |
| Department ticket visibility | Assigned user + authorized departmental coordinator + EFM scope, with effective-dated membership. | EFM + IAM + InfoSec |
| Primary department, priority, due dates, SLA, reassignment and closure | Approve state diagram, RACI, calendars, independent review and exception policy before build. | EFM management |
| Automatic reminders/escalation | Deterministic reminders first; approve timers, channel, recipients, quiet hours and failures. No auto-reassignment/closure. | EFM + IT |
| Documents, licensing, retention | Named owner and classification per source; explicit lifecycle and ACL. | Document owner / Legal / Compliance / InfoSec |
| Model/runtime/hosting | Benchmark three model candidates and three runtimes with synthetic corpus on approved isolated compute. | IT architecture / infrastructure / InfoSec / Legal |
| Public repository visibility | Confirm policy authorization; perform history/artifact review and incident response as indicated. | Management / IT security |
| Audit content and retention | Metadata-first; no raw prompts by default; define access, tamper-resistance, retention and legal hold. | InfoSec / records owner / Legal |
| Performance/currencies/department scorecards | Define metrics, denominators, currency, periods, exclusions and small-sample handling. | EFM management / Finance / data owner |

## 13. Phased plan and next milestone

| Phase | Scope | Exit evidence / gate |
|---|---|---|
| **2A — Architecture validation (this document)** | Source-backed baseline, three-capability boundaries, proposed access/data/API model, model/runtime shortlist, threat model, decisions. | EFM, IT and InfoSec accept/revise the design; no code implied. |
| **2B — Business and security decisions** | Workshops to approve confirmed-fraud definition, role/department matrix, ticket lifecycle, due-date/escalation, data fields, document governance, retention and model acquisition. | Signed decision record and named service/data owners. |
| **2C — Synthetic feasibility pilot** | Isolated model/runtime comparison; deterministic read-only query; one synthetic policy document with citations; five-role denial matrix. Separate ticket workflow tabletop/prototype remains non-production. | Reproducible benchmark, zero unauthorized retrieval in test set, source reconciliation, operational resource results, InfoSec review. |
| **3 — Coordination engine foundation (separate workstream)** | After approval, design/schema/API/UI/tests for departments, memberships, requests, assignments, response versions, history and audit. Initially no automatic escalation. | Business lifecycle UAT, department isolation and maker-checker tests. |
| **4 — Knowledge retrieval and assistant** | Approved documents, ACL-filtered retrieval, citation/versioning and bounded assistant UI/API. | Source-owner approval, injection/privacy tests, human-use acceptance. |
| **5 — Historical intelligence and metrics** | Deterministic trends, explainable comparisons and response performance after sufficient reliable ticket data. | Reconciled definitions, date/currency and denominator acceptance. |
| **6 — Controlled operational hardening** | Resilience, backup/restore, monitoring, audit protection, retention, incident response, rollout/rollback and role recertification. | IT/InfoSec and EFM approval; formal change authorization. |

**Next implementation milestone:** do not code yet. Hold a requirements/architecture decision workshop with EFM, IAM, Information Security, infrastructure, DBA/data owners, records/document owners, Legal/Procurement as needed. Approve the five-role × capability matrix and ticket lifecycle before any database or permission design is committed.

## 14. Limitations

- Repository inspection is not runtime UAT, deployment verification, security certification, or approval.
- No AI model was installed or benchmarked; memory and latency figures are planning ranges only.
- The current host hardware, network, egress, document platform, organizational directory, and AI operational support were not validated in this phase.
- Public repository visibility is verified; whether publication is authorized and whether any historical artifact is sensitive requires a separate bank review.
- The full ticket workflow, role mapping, status definitions, due-date policy, escalation, evidence ACL, closure authority and retention remain decisions.
- No source code, database, migration, role, application behavior, model service, environment, or live server was modified.

## 15. External technical references

These primary model/runtime sources were consulted on 26 November 2026. They are vendor/project statements, not independent quality or security certification:

- [Qwen3-14B model card](https://huggingface.co/Qwen/Qwen3-14B) — parameter count, context, multilingual statement and Apache-2.0 metadata.
- [Google Gemma 3 12B model card](https://huggingface.co/google/gemma-3-12b-it) — multilingual/context claims and Gemma-specific terms.
- [Mistral Small 3.1 24B model card](https://huggingface.co/mistralai/Mistral-Small-3.1-24B-Instruct-2503) — context, listed languages, license and quantized local fit statement.
- [Ollama API introduction](https://github.com/ollama/ollama/blob/main/docs/api/introduction.mdx) and [FAQ](https://github.com/ollama/ollama/blob/main/docs/faq.mdx) — local API and bind behavior.
- [llama.cpp server documentation](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) — local quantized inference and serving features.
- [vLLM online serving documentation](https://docs.vllm.ai/en/stable/serving/openai_compatible_server/) — compatible serving APIs and operating surface.
- [EFM-FIR GitHub repository](https://github.com/Gashaw512/EFM-FIR) — page currently labels the repository `Public`.
