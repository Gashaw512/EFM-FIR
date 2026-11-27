# Implementation Roadmap — EFM Intelligence Agent

## Increment 1 status — typed conversational context and orchestration

**Implemented on the current development branch; synthetic demo only.** The query endpoint now delegates to an orchestration service, maintains bounded typed owner-scoped context in process memory, validates local-model proposals against existing capabilities and filter choices, and runs approved analytics through deterministic Python services. The current frontend response contract was retained. No database schema, migration, role grant, or live-source integration changed. Focused tests are documented in [Development and Testing](DEVELOPMENT_AND_TESTING.md); architecture and limits are in [Architecture](ARCHITECTURE.md).

This does not complete model quality evaluation, persistent/multi-worker context, production retrieval, or authorization redesign. Continue to require business, data-owner, IT, and Information Security approval before any non-synthetic data access.

## Increment 2 initial productization slice

The current branch adds (1) deployment-derived runtime policy that enables the synthetic APIs only under explicit demo mode, (2) a source-aware overview with permission-filtered capability metadata, and (3) an Ollama adapter boundary with health/model digest and a single concurrent chat call. Provider settings remain trusted server environment settings; there is no admin configuration UI, approval/version history, training execution, or provider activation workflow. No role permissions were expanded.

Durable department coordination is not started: no verified isolated PostgreSQL test service or department ownership authorization model is established in this increment, and existing roles alone cannot safely express department scope. Do not operationalize the current process-local workflow. Before proceeding, approve the department directory/membership source, requester/assignee/reviewer authority, SLA calendar, escalation recipients, attachment policy, closure separation, retention, and migration/backup approach. A later migration must be forward-only and tested against an independently verified disposable PostgreSQL database.

## Phase 1 semantic-planning continuation (27 November 2026)

The synthetic semantic catalogue now separately describes metrics, dimensions, business terminology and executable capabilities. The model planner is required to provide objective type, selected metrics and operation-specific text grounded in the current question or validated previous user question. The service rejects unsupported financial measures, capability/permission mismatches, invalid filters, unsupported dates, scope inconsistencies and ungrounded operations before deterministic execution. A regression in named quarter-comparison output was corrected; the safe focused suite is **71 passed**.

An evaluation harness and 23-case synthetic dataset are checked in. The installed Ollama `qwen3.5:0.8b` was detected, but the harness did not run inference because available RAM was 0.62 GiB (<2 GiB required). Thus only mocked/deterministic tests passed; model accuracy/latency is not established. No production source, Clari5, schema, migration, permissions, frontend source, or deployment changed.

**Planning basis:** assessment as of 26 November 2026. Timeline is indicative and depends on approvals, infrastructure and resource availability.

## 1. Phase overview

| Phase | Indicative duration | Main deliverables | Exit gate |
|---|---:|---|---|
| 1. Existing-system assessment | 1–2 weeks | Current-state architecture, code/data map, business gaps, security observations | EFM and IT validate baseline |
| 2A. Architecture validation | Design proposal documented | Three-capability architecture, source-backed access matrix, conceptual models, proposed APIs, model/runtime shortlist, threat model and decisions | EFM, IT and Information Security review; no implementation approval implied |
| 2B. Business and security decisions | Before code | Confirmed-fraud definition, roles/departments, ticket lifecycle, due dates/escalation, document/data rules, retention and accountable owners | Signed decision record |
| 2C. Synthetic feasibility pilot | After 2B approval | Model/runtime comparison, deterministic read-only query, one synthetic policy source with citations, authorization tests across five roles; ticket workflow tabletop | Reproducible benchmark, zero unauthorized retrieval in test set, InfoSec review |
| 3. Coordination engine foundation | Separate approved workstream | Department membership, incident-linked requests, assignment/response history, review and audit; start without automatic escalation | Business workflow UAT and department-isolation tests |
| 4. AI foundation | After runtime approval | Isolated runtime, bounded API, model evaluation and synthetic assistant UI | Model/runtime and API security gate |
| 5. Knowledge intelligence | After corpus approval | ACL-aware approved-source retrieval, citations and version/deletion lifecycle | Document owner and security acceptance |
| 6. Historical intelligence | After reliable definitions/data | Deterministic trends, explainable historical comparisons, then approved response-performance measures | EFM definition and reconciliation acceptance |
| 7. Security and testing | 2–3 weeks | Access, injection, leakage, accuracy, performance, resilience and audit evidence | Information Security and test sign-off |
| 8. UAT and deployment readiness | 1–2 weeks | UAT, runbooks, backup/restore, rollback, support and release evidence | Formal production change approval |

A limited AI feasibility pilot estimate of 10–16 weeks is an earlier planning range, not a commitment; it excludes the separate coordination-engine workstream. Parallel work may shorten calendar time; workflow decisions, procurement or infrastructure work may extend it.

## 2. Detailed milestones and dependencies

### Phase 1 — Existing system assessment
- Confirm the deployed commit and environment differ or align with repository source.
- Map API, database, permissions, UI and operational deployment.
- Confirm incident data dictionary and definitions.
- Confirm whether any separate ticketing platform exists outside the inspected repository.
- Record limitations and unresolved ownership decisions.

**Dependency:** repository and system owner access.

### Phase 2A — Architecture validation
- Review `PHASE_2_ARCHITECTURE_VALIDATION.md` and resolve conflicts with the earlier assessment baseline.
- Confirm the independent but integrated boundaries for advisory AI, deterministic coordination, and historical analytics.
- Review the current five-role grant matrix; do not add grants at this stage.
- Confirm the public-repository visibility decision and initiate any source-history review through the approved security process.

**Dependency:** EFM, IT, Information Security, DBA, infrastructure and data owners.

### Phase 2B — Business and security decisions
- Approve confirmed-fraud definitions and treatment of imported/legacy records.
- Approve department source, department scope, ticket lifecycle, review/closure, due dates, reminders and escalation rules.
- Approve role-to-capability permissions, sensitive fields, document ACLs, audit content and retention.
- Approve host/network, model artifact acquisition, license review, support ownership and test-data boundary.

**Exit:** signed decision log and named owners; no approval is implied by this roadmap.

### Phase 2C — Synthetic feasibility pilot
- Evaluate at least three local model candidates and suitable runtimes using a synthetic English/Amharic test set.
- Demonstrate one deterministic read-only incident query and one approved synthetic policy document with citations.
- Test that unauthorized roles cannot retrieve records/documents through direct API calls.
- Conduct a coordination process tabletop; do not create live assignments or send reminders.

**Exit:** reproducible benchmark, source reconciliation, zero unauthorized retrieval in the defined test set, and InfoSec review.

### Phase 3 — Coordination engine foundation (separate workstream)
- After business approval, implement department membership and ticket lifecycle as deterministic business workflow, independent of AI availability.
- Preserve the incident as parent; maintain assignment, response and transition history.
- Implement server-side department/object authorization, maker-checker rules, audit, idempotency and due-date semantics.
- Initially provide reminders only under approved rules; do not auto-assign, auto-close or change incident status.

**Exit:** end-to-end synthetic department UAT, segregation-of-duties and access-boundary acceptance.

### Phase 4 — AI foundation
- Provision isolated non-production compute.
- Approve runtime and exact model artifact.
- Verify provenance, license and hash.
- Implement bounded local inference client and service health.
- Integrate through existing authenticated API boundary.
- Implement quotas, timeouts, kill switch and safe error handling.
- Demonstrate synthetic question/answer only.

**Exit:** no external transmission; all existing roles denied/allowed as approved; runtime isolated.

### Phase 5 — Knowledge intelligence
- Select approved policy/procedure documents.
- Implement parser sandbox, malware scanning and source provenance.
- Add classification/ACL metadata and version lifecycle.
- Build retrieval index and source citations.
- Test access revocation and deletion propagation.
- Evaluate injection resistance.

**Exit:** every returned excerpt is authorized and traceable.

### Phase 6 — Historical intelligence
- Implement deterministic query intents and approved metrics.
- Reconcile results against known synthetic datasets.
- Implement historical similarity with explainable attributes.
- Add departmental response metrics only after the coordination engine has an approved, sufficiently complete dataset and denominator definitions.
- Keep communication drafting, if approved, advisory and source-backed; it does not send messages or change workflow state.

**Exit:** business definitions, outputs and references accepted by EFM.

### Phase 7 — Security and testing
- Threat-led testing, role isolation, PII leakage, prompt injection and malformed output.
- Validate citation accuracy and abstention.
- Load/resource testing and resilience.
- Dependency/model vulnerability and license review.
- Audit and retention verification.

**Exit:** no unresolved critical/high security issue; approved residual risks documented.

### Phase 8 — UAT and deployment
- UAT test execution by named roles.
- Verify human approval and user training.
- Confirm production sizing, network, monitoring and support.
- Test backup/restore, model rollback and AI disablement.
- Obtain business, IT, Information Security and change approvals.

**Exit:** formal production release authorization.

## 3. Proposed responsibilities

| Responsibility | Proposed owner |
|---|---|
| Business requirements, use cases, acceptance | Enterprise Fraud Management |
| Application integration and code | EFM-FIR application/IT team |
| AI model evaluation and orchestration | AI/ML engineering |
| Data access and read-only views | DBA / data owner |
| Host, network, backup and monitoring | Infrastructure |
| Threat model, security testing and approval | Information Security |
| Document classification and source approval | Document owners / compliance / legal as relevant |
| UAT coordination and sign-off | EFM business owner and IT test lead |
| Production change and rollback authority | Bank change management / service owner |

Owners are proposed; management must assign named accountable roles.

## 4. Approval gates

- G0: current-state baseline accepted.
- G1: business scope and definitions approved.
- G2: architecture, access matrix and threat model approved.
- G3: local runtime/model/license approved.
- G4: retrieval data sources and ACL model approved.
- G5: functional and AI quality acceptance.
- G6: Information Security and resilience sign-off.
- G7: UAT and production change authorization.

No gate is implied to have passed merely because documentation exists.

## 5. First implementation milestone

Recommended next milestone: complete Phase 2B approval decisions, then conduct the Phase 2C synthetic feasibility pilot. Demonstrate (a) local inference on isolated bank-controlled non-production compute, (b) one deterministic incident count/category query through existing EFM-FIR authorization, (c) one approved synthetic policy document with citation, and (d) denial of unauthorized retrieval for all five existing roles. Hold a coordination workflow tabletop separately. No schema migration, production data, ticket mutation, Clari5 integration or external communication is included.
