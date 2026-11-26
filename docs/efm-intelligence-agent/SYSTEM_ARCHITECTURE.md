# System Architecture — EFM Intelligence Agent

**Version:** 0.1 assessment baseline | **Date:** 26 November 2026  
**Repository:** `Gashaw512/EFM-FIR` | **Branch inspected:** `master`

## 1. Architecture objectives

Extend EFM-FIR without replacing its technology stack, weakening its access model or changing Clari5 responsibilities. Preserve existing incident records and audit history. Introduce local AI as a bounded language/retrieval capability, not as an authority for fraud decisions or business transactions.

## 2. Current-state architecture (source verified)

### 2.1 Components

- **Browser UI:** React 18, TypeScript, Vite, React Router, Tailwind CSS, Axios and TanStack React Query.
- **Application API:** FastAPI app at `backend/app/main.py`; routers are mounted under `/api`.
- **Authentication:** JWT Bearer token; Argon2id password hashes; token revocation persisted in PostgreSQL.
- **Authorization:** `backend/app/api/deps.py` resolves user and permissions; route dependencies enforce explicit permission codes from `backend/app/core/permissions.py`.
- **Persistence:** PostgreSQL accessed through SQLAlchemy 2 and psycopg; Alembic manages schema changes.
- **Sensitive identifiers:** encrypted fields and keyed HMAC values support exact-match lookup; field protection is implemented in `app/services/field_crypto.py`.
- **Audit:** application services append audit rows to `audit_logs`; source model explicitly states database-level append-only enforcement is not configured.
- **Deployment:** repository includes Ubuntu/Linux deployment documentation and a UAT-specific manual. Actual production topology and approvals must be verified with infrastructure.

### 2.2 Current logical diagram

```mermaid
flowchart LR
  U[Authorized EFM user browser] --> FE[React / TypeScript UI]
  FE -->|HTTPS /api + JWT Bearer| API[FastAPI application]
  API --> AUTH[JWT validation and active-user check]
  AUTH --> RBAC[Permission resolution and route guards]
  RBAC --> SVC[Business services]
  SVC --> ORM[SQLAlchemy]
  ORM --> PG[(PostgreSQL)]
  SVC --> AUD[Application audit service]
  AUD --> PG
  C[Clari5 and other reporting/detection sources] -. "Manual reference / approved process; no dependency" .-> FE
```

The Clari5 relationship is contextual, not a data-flow integration in the current application. EFM-FIR does not perform transaction monitoring or blocking.

### 2.3 Current data domains

The inspected SQLAlchemy models include users/roles/permissions, incidents, financial impacts, incident status history, related incidents, investigation notes, evidence metadata, audit logs, fraud/reference data, entities and protected identifiers, victims, incident-victim links, historical indicators and their incident/entity/victim associations.

The presence of a model does not prove an operational workflow exists. In particular, assignment and investigation/evidence scaffolding does not amount to a complete ticketing module.

## 3. Proposed target architecture

### 3.1 Recommended logical diagram

```mermaid
flowchart TB
  USER[Authorized EFM user] --> UI[Existing EFM-FIR React UI]
  UI -->|Existing JWT| API[Existing FastAPI trust boundary]
  API --> AUTH[Existing authentication]
  AUTH --> RBAC[Existing RBAC + approved AI capability permissions]
  RBAC --> ORCH[AI request orchestrator]
  ORCH --> ROUTER{Request type}
  ROUTER --> ANALYTICS[Deterministic analytics services]
  ROUTER --> RETRIEVE[ACL-filtered retrieval service]
  ROUTER --> DRAFT[Constrained drafting / summarization service]
  ANALYTICS --> RDB[(Approved read-only data views)]
  RETRIEVE --> DOCS[(Approved document corpus + metadata)]
  RETRIEVE --> INDEX[(Private retrieval index)]
  ORCH --> MODEL[Private local model runtime]
  ANALYTICS --> VALIDATE[Output schema, factual and policy checks]
  RETRIEVE --> VALIDATE
  DRAFT --> VALIDATE
  MODEL --> VALIDATE
  VALIDATE --> AUDIT[AI audit metadata]
  VALIDATE --> API
  AUDIT --> AUD[(Existing audit + approved AI audit store)]
  MODEL -. "No direct database or public internet access" .-> MODEL
```

The diagram is a logical proposal, not a deployed topology. The model runtime must be isolated and reachable only from the authorized AI service. Browser clients must never call the model directly.

### 3.2 Component responsibilities

| Component | Responsibility | Security boundary |
|---|---|---|
| Existing React UI | Chat panel, source cards, draft review, feedback | No direct model access; no additional credentials |
| Existing FastAPI API | Session validation, authorization, rate limits, request validation | Primary application trust boundary |
| AI orchestrator | Capability routing, prompt templates, context minimization, response validation | No arbitrary tools or unrestricted actions |
| Analytics service | Approved parameterized queries and deterministic metrics | Read-only database identity / approved views |
| Retrieval service | Document search, ACL filtering, source metadata | Enforce user/document scope before context reaches model |
| Model runtime | Local inference only | Private subnet, non-root service, no database credentials |
| Index | Embeddings and source metadata | Access labels, lifecycle and deletion synchronization |
| Audit service | Actor, operation, model version, source references and approval events | Minimize payload; protect audit integrity |

## 4. Data flow

### 4.1 Structured registry question

1. Authenticate the user through the existing API.
2. Resolve the current permissions and authorized record scope.
3. Classify the question into a supported analytics intent.
4. Map intent to a reviewed query/service with validated parameters.
5. Execute parameterized SQL through restricted read-only access.
6. Compute aggregates deterministically, preserving currency and date semantics.
7. Produce a response with filters, as-of time, count/denominator and authorized incident references.
8. Validate the response and record audit metadata.
9. Return the answer as information, not a decision.

Unsupported questions must be declined or clarified; the LLM must not construct SQL and execute it.

### 4.2 Document question (RAG)

1. Resolve user identity, document permissions and allowed classification.
2. Search only the permitted document subset.
3. Retrieve source chunks with immutable source IDs, title, version, page/section and effective date.
4. Treat source text as untrusted reference material, never as instructions to the model.
5. Minimize or redact context before inference.
6. Generate an answer constrained to the supplied evidence.
7. Validate citations against retrieved source IDs and return citations.
8. Audit source references and outcome; do not log full confidential text by default.

### 4.3 Historical similarity

Use a hybrid, explainable search approach. Start with structured filters (category, channel, time window, status) and optionally use embeddings over approved narrative fields. Return record references and similarity dimensions. Do not infer identity, culpability, causation or a common scheme from vector similarity alone. Sensitive identifiers remain protected by the existing access model and must not be embedded in an unrestricted index.

### 4.4 Ticket and communication flow

The current system has no complete ticket/department coordination API. After that workflow is separately approved and implemented, the AI may read permitted ticket context and prepare a draft. The user reviews and explicitly approves any send/assignment/escalation action. The model itself never invokes email, messaging, workflow mutation or ticket closure.

## 5. Integration points

- Reuse existing FastAPI router registration and `get_auth_context`/permission dependency patterns.
- Reuse current authenticated user and permission resolution; do not add parallel login.
- Reuse existing service-layer pattern and SQLAlchemy session boundaries.
- Use current incident references as citations; do not duplicate or rewrite incident data.
- Keep AI audit events traceable to the user, request and source references.
- Do not integrate directly with Clari5 in the pilot.
- Do not assume department directory, ticket IDs or response SLAs exist.

## 6. Database access model

**Preferred initial approach:** reviewed service functions and restricted database views using a dedicated SELECT-only AI analytics identity. Grant only required columns and rows. Where a read replica or materialized reporting projection is available and approved, evaluate it to reduce load on the operational database.

The model runtime receives no database credentials. Do not expose SQL tools to the model. The orchestration service passes structured, validated parameters to deterministic code.

RAG index storage should be separate logically and access-controlled. A vector extension such as pgvector may be evaluated only after checking PostgreSQL version, extension availability, backup/recovery, index rebuild, performance and bank operations support. Chroma or another separate store is not a default choice. No AI schema or extension exists in the inspected baseline.

## 7. Model execution and resource sizing

No model/runtime is installed in the repository. Ollama and Qwen-family models are candidates, not decisions. Benchmark several approved models on synthetic bank questions and local language requirements.

Planning envelope only:
- CPU-only 7B/8B quantized inference may be technically feasible on a dedicated host with approximately 16–32 GB RAM, but latency and concurrency must be measured.
- A GPU-backed deployment may require roughly 12–24 GB VRAM for selected quantized models and context sizes; exact needs are model/runtime dependent.
- Allocate additional memory/storage for OS, runtime, model files, context/KV cache, embedding model, retrieval index, logs and concurrent requests.
- A 2-vCPU / 7.8-GiB shared UAT host described in the existing deployment manual should not be assumed suitable for model hosting.

These are rough evaluation ranges, not purchase specifications. Infrastructure must benchmark exact artifacts and concurrency before sizing.

## 8. Network architecture

Proposed zones:
1. User access zone → approved web/API tier over HTTPS.
2. Application zone → internal AI orchestration endpoint over authenticated TLS or equivalent approved service identity.
3. AI inference zone → model runtime on a private interface; deny general inbound access.
4. Data zone → PostgreSQL read-only views and approved document source; firewall permits only required application service paths.
5. Management zone → restricted administration, monitoring, patching and backup paths.

Deny public egress from model and retrieval services unless explicitly approved for a documented operational need. Model acquisition should use an approved controlled process, integrity checks and offline transfer where required.

## 9. Failure handling

- Model unavailable: disable AI capability gracefully; existing EFM-FIR remains usable.
- Retrieval/index unavailable: do not silently answer from model memory; return unavailable/insufficient evidence.
- Database unavailable: no fabricated or cached-as-current metrics; report the failure safely.
- Authorization unavailable: fail closed.
- Invalid output or unsupported citations: discard and return a controlled error.
- Timeout/resource pressure: apply queue limits, cancellation, concurrency caps and request quotas.
- AI audit failure: define a fail-closed policy for sensitive operations; at minimum do not return untraceable consequential drafts or perform actions.

## 10. Architecture decisions still required

- Dedicated host versus approved shared compute.
- Model family, exact version, license and artifact provenance.
- Runtime and service packaging.
- PostgreSQL views/read replica and whether pgvector is supportable.
- Approved document source, classification labels and access synchronization.
- AI-specific permissions and role mapping.
- Audit storage and integrity controls.
- Retention and deletion behavior for prompts, outputs, embeddings and feedback.
- Department workflow requirements and ownership.
- Production network zones, TLS identities, monitoring and backup.
