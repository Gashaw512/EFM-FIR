# EFM-FIR Product Architecture and Increment 0 Assessment

**Assessment date:** 28 November 2026
**Branch and source snapshot:** `feature/efm-intelligence-platform-foundation`, `a43069b7a53a91278846a8f3b71fa9439e168c35`
**Purpose:** Source-grounded current-state audit and proposed architecture for the next governed product increments.
**Scope:** Documentation only. No application behavior, database, permissions, deployment, or production configuration was changed. No database was queried.

## Executive assessment

EFM-FIR is a modular-monolith incident registry with persistent incident, party, victim, reusable-indicator, review-history, reporting, and audit records. The production-oriented application API retrieves and changes these records through authenticated FastAPI routes and SQLAlchemy services. Existing roles and permission codes are resolved by the backend. The assistant currently available in the application is a separately gated synthetic-data demonstration: it analyzes a fixed fixture, optionally calls loopback Ollama, and uses deterministic Python for calculations. It is not a production-data assistant or a knowledge-document retrieval system.

The code contains useful building blocks for broader operations—an incident officer field, investigation-note and evidence-metadata tables, incident status history, and a synthetic coordination lifecycle—but those do not collectively provide an operational assignment, evidence-file, or departmental ticketing workflow. In particular, the coordination demo is process-local and resets, while the corresponding operational tables and department-scoped permissions do not exist.

The recommended direction is to retain the existing modular monolith and existing record owners; first approve departmental ownership, evidence/document handling, form configuration, approvals, and access scope; then implement durable deterministic workflow and evidence services before permitting AI retrieval over those sources. AI should remain an advisory interface over application services. It must never determine access, directly query a database, or perform workflow actions.

> **Product boundary:** Repository guidance says EFM-FIR is an internal confirmed-fraud incident registry and must not integrate with, depend on, or replace Clari5. This assessment follows that boundary. Prior extension documents that discuss Clari5 are proposals/history, not authorization to connect it.

## How to read findings

| Label | Meaning |
|---|---|
| **Verified in source** | Directly observed in the checked-out application source, models, migrations, routes, or configuration. This does not establish deployed behavior. |
| **Documented; not runtime verified** | Recorded by an existing report/runbook, but this increment did not repeat the runtime test. |
| **Proposed design** | A target behavior or architecture recommendation; not implemented. |
| **Requires management approval** | Business ownership, process, policy, or acceptance decision is needed before implementation. |
| **Requires IT / Information Security approval** | Infrastructure, identity, data handling, security, or operational approval is needed. |

The source snapshot is not a live-server assessment. The latest MVP1 report says browser acceptance and database-backed local login were not verified and UAT deployment was not performed. See [MVP1 Final Acceptance and UAT Report](MVP1_FINAL_ACCEPTANCE_AND_UAT_REPORT.md). `TECHNICAL_AUDIT.md` is explicitly a historical baseline; current source and later status records take precedence.

## 1. Current architecture

### Application shape

**Verified in source:** The repository is a React 18 / TypeScript / Vite / Tailwind frontend and FastAPI / SQLAlchemy 2 / Pydantic / Alembic backend, with PostgreSQL configured via server environment. It is a modular monolith, not a set of services. `frontend/src/App.tsx` mounts pages inside the shared protected layout. `backend/app/main.py` mounts API routers under `/api`; services implement domain and persistence operations; SQLAlchemy models are collected in `backend/app/models/__init__.py`.

```mermaid
flowchart LR
  U[Authorized bank user] --> FE[React application and shared layout]
  FE -->|JWT API request| API[FastAPI router and authorization dependency]
  API --> S[Domain service]
  S --> ORM[SQLAlchemy models and transaction session]
  ORM --> PG[(PostgreSQL)]
  API --> AUD[Application audit service]
  AUD --> PG
  FE -->|Synthetic workspace only| DEMO[Deployment-gated synthetic API]
  DEMO --> FIX[Fixed synthetic incident fixture]
  DEMO --> PLAN[Optional bounded local-model planner/explainer]
  PLAN -. no DB credentials or direct query .-x PG
  PLAN --> PY[Validated Python calculation and evidence]
```

`backend/app/main.py` also constrains an explicitly enabled demo deployment to loopback and denies non-demo application API roots. `backend/app/core/config.py` requires the demo database to be loopback PostgreSQL database `efm_fir_demo`. These are source-verified guardrails; no startup or live network verification was performed for this assessment.

### Current frontend destinations and authoritative ownership

| Destination / route | Authoritative business purpose and source | Main users (per current route grants) | Current actions and dependencies | Status and disposition |
|---|---|---|---|---|
| Dashboard `/` | Operational overview sourced from persisted incidents and financial impact | Incident viewers; administrator oversight receives a distinct redacted scope | Counts, status/category/source/branch/time summaries and incident drill-down; not a task/SLA inbox | **Verified in source. Keep.** Do not treat note-based follow-up summaries as managed tasks. |
| Incident Registry `/incidents` and `/incidents/new` | Authoritative record intake, search, import, and incident lifecycle | Officers create; incident viewers/reviewers inspect; review/edit rights are explicit | Generated incident reference; draft/submit; filters, paging, sorting, historical import; opens detail | **Verified in source. Keep as sole incident registry.** No monitoring/alert detection or automatic Clari5 intake. |
| Incident Details `/incidents/:id` | Authoritative view of one incident and its connected records | Incident view/oversight; specific sections are further permission filtered | Edit/status/confirmation actions; linked entities, victims, indicators, related incidents, status/audit history | **Verified in source.** No general assignment, notes editor, file evidence workflow, or ticket lifecycle was found in route/service search. |
| Historical Intelligence `/intelligence` | Cross-record search/discovery | A specific union of incident, oversight, entity, victim, and indicator search permissions | Incident filters, profile and victim lookup, exact protected indicator search, contextual profile/detail navigation | **Verified in source. Keep as discovery owner.** It is not a classifier or automated fraud detection engine. |
| People & Organizations `/entities` | Reusable profiles of individual, organization, or unknown parties | Entity view/create/edit/review grants; sensitive data separately granted | Incident-specific role/status/source/evidence reference/confidence; review history; reusable identifiers | **Verified in source. Keep distinct.** Incident association is not guilt. |
| Victim Registry `/victims` | Affected customers/parties and victim-specific information | Victim view/search/create/edit/review and sensitive visibility are distinct | Protected profile, incident losses/exposure/recovery, claim/notification state, linked indicators subject to permissions | **Verified in source. Keep separate** from investigated/associated party profiles due to purpose and privacy model. |
| Identifiers / indicator profile `/indicators` | Reusable protected indicator record and its associations | `indicator.search`, `indicator.create`, and `indicator.reveal` are separate grants | Exact-value lookup; encrypted value/HMAC; links to incidents, entities, and victims; contextual access | **Verified in source. Keep capability; no top-level sidebar entry.** Discovery belongs in Historical Intelligence and links in incident/profile context. No edit/deactivate lifecycle was found. |
| Reports `/reports` | Persisted-record reporting and authorized exports | `report.view`; exports also require `export.records` where applicable | Filtered incident/historical reports and export | **Verified in source. Keep separate** from Dashboard; it owns report retrieval/export, not conversational synthesis. |
| Reference Data `/references` | Approved incident form/reference maintenance | `reference.manage` | Fraud types/codes/subtypes, channels, branches, statuses/controlled values | **Verified in source. Keep.** No general department/scenario catalog was found. |
| Audit `/audit` | Cross-cutting accountability records | `audit.view` | Search and inspect application-recorded audit events | **Verified in source. Keep.** The model documentation says database-level append-only enforcement is not configured; do not call it immutable/tamper-proof. |
| User administration `/admin` | User and existing role lifecycle | `user.manage` | User create/update/activation and role assignment | **Verified in source. Keep.** No department membership / team directory is present. |
| System Status `/status` | Administrator operational diagnostics | `system.health.manage` | Runs/reviews health snapshots and restricted diagnostic logs | **Verified in source.** This is not enterprise monitoring, alerting, DR assurance, or backup proof. |
| EFM Intelligence `/efm-intelligence` | Synthetic natural-language assistant, synthetic analytics/report demo, sample report import, process-local coordination demo | Route grants incident-view/oversight/report; individual operations enforce their own backend checks | Uses synthetic fixtures only and optional local model; contextual links return to authoritative modules | **Verified in source, demo scope only.** Keep explicitly labelled and do not duplicate operational modules. |

No additional “Evidence,” “Scenario,” “Department Requests,” or “Knowledge Centre” operational route is evidenced by `App.tsx`. Do not add menu links until the underlying authenticated workflow is implemented and permissions are approved.

## 2. Existing business process and ownership

### Incident lifecycle

**Verified in source:** Incident creation and submission are in `backend/app/api/incidents.py` and `backend/app/services/incidents.py`. The service generates the incident reference and manages the persisted record and `FinancialImpact`; submission checks configured required fields. Incident status transitions have explicit allowed transitions and write `IncidentStatusHistory` plus audit events. Fraud confirmation is a separate boolean transition with a reason and audit event. Incident status and confirmed-fraud decision must not be conflated with any future ticket status.

```mermaid
flowchart LR
  IN[External source / staff report] --> REG[Incident Registry: draft or submit]
  REG --> DETAIL[Incident Details]
  DETAIL --> PARTIES[People & Organizations association]
  DETAIL --> VICTIMS[Victim association]
  DETAIL --> IND[Reusable indicator links]
  DETAIL --> HIST[Historical Intelligence]
  DETAIL --> REVIEW[Existing status review / fraud confirmation]
  DETAIL --> AUD[Audit Trail]
  DETAIL --> DASH[Dashboard / Reports]
  DETAIL -. future, approval required .-> TICKET[Departmental request workflow]
  TICKET -. independent status and audit .-> REVIEW
```

The solid links represent capabilities found in source; the dashed ticket workflow is not operational. Detection itself remains outside EFM-FIR. A manually recorded external alert/reference is not an integration.

### Assignment, investigation, evidence, approvals

| Capability | Existing source evidence | Actual gap / interpretation |
|---|---|---|
| Incident assignment | `Incident.assigned_officer_id` and `reporting_department` fields | A field is not an assignment workflow. Source search found no assignment UI/API, department catalog/membership, assignment history, reassignment reason, or employee workload queue. **Partial data field only.** |
| Investigation findings | `InvestigationNote` table has note type/body/follow-up date/author/time | No incident note create/read/update API or page workflow was found in current router/service search. Do not claim active investigation journal or actionable follow-up queue. |
| Evidence documents | `EvidenceMetadata` stores incident ID, original filename, storage key, content type, checksum, uploader and timestamp | Metadata model exists, but source search found no upload/download/storage authorization, malware scanning, retention, classification, or evidence service/API. `storage_key` does not prove file handling works. **Not a usable evidence workflow.** |
| Entity association evidence | `IncidentEntity` stores role, association status, source, evidence reference, confidence, review actor/time/reason; history records status change | **Implemented as relationship metadata**, not a document attachment. Status and confidence are context-bound and cannot establish guilt. |
| Incident review and confirmation | Status transition service, `IncidentStatusHistory`, confirmation endpoint and audit | Review and fraud confirmation exist. Current grants permit `incident.review` to Manager and Supervisor; the source transition rules do not establish a distinct approval-role or maker-checker policy. **Requires management review before broader claims/changes.** |
| Closure and reopening | Current incident status graph includes Closed, Rejected, Reopened | Status transitions exist. A separate closure reason/approval entity or closure review sign-off was not found. Do not interpret “Closed” as proof that all assigned departments have completed work. |
| Overdue/escalation | `InvestigationNote.follow_up_date`; synthetic demo computes overdue requests and offers escalation draft | No durable operational SLA scheduler, notification integration, assignment escalation, or request escalation is implemented. Demo drafts do not send messages or update real cases. |

### Scenario and department ownership

**Verified in source:** `FraudType` / `FraudSubtype` are reference categorization structures. `Incident.reporting_department` is a text field, not a normalized responsible department FK. `Branch` is a distinct reference. The coordination demo department list comes from demo configuration. No `Department`, `Scenario`, `UserDepartmentMembership`, scenario owner, scenario form schema, or scenario-to-department relationship is present in `backend/app/models` and its exported model set.

**Proposed design:** Keep fraud categorization, organizational ownership, and branch location distinct. If EFM needs scenarios, define them as versioned business reference entities with an accountable owner, effective dates, linked category/type, approved required data, and a separately governed handling department. Confirm whether “scenario” means fraud scheme, operational response playbook, business product/channel, or case type before selecting a model.

**Requires management approval:** Department of record, owner/coordinator, response obligations, mappings from categories/scenarios to departments, and whether one incident can have multiple parallel owning departments.
**Requires IT / Information Security approval:** Source of department identity and membership (HR/IAM or a controlled directory), sync/freshness behavior, and failure/termination handling.

## 3. Authentication, authorization, and role boundaries

**Verified in source:** `get_auth_context` validates Bearer JWT, token revocation, active user, and loads the current permission set from the database on API requests. `require_permission` / `require_any_permission` enforce server-side grants. Frontend navigation is permission-filtered for usability but is not the security boundary. Admin incident oversight is explicitly separated as `incident.oversight.view`; it must not be treated as full sensitive incident access.

| Current role | Existing grants relevant to this architecture (source-defined) | Current access implication |
|---|---|---|
| System Administrator | Incident oversight (redacted), user management, reference management, audit, system health | Administrative oversight is not a blanket incident/PII grant. No current Knowledge approval, department assignment, model governance, or training permission. |
| EFM Manager | Incident view/review, reports/export, entity view/review, victim view/review, indicator search | Can review configured incident/party processes and reports; no sensitive victim/entity reveal, indicator reveal, or department scope. |
| EFM Supervisor | Incident view/edit/review, reporting, entity and victim sensitive/review/edit/create as listed, indicator search/create/reveal | Broad existing operational grants; does not automatically establish department-level access or independent reviewer status. |
| EFM Officer | Incident view/create/edit, entity sensitive/create/edit, victim search/create, indicator search/create | Can perform registered operational creation/updates within grants; cannot be assumed to approve/close own work under a future maker-checker design. |
| Read-Only EFM User | Incident view, report view, entity view | Read-only entity/incident visibility; not victim or indicator access by default. |

The exact source matrix is `backend/app/core/permissions.py`; additional access is enforced at each API. Do not add broad grants to make a new workflow convenient. Department/resource-scope grants and document ACLs are absent. **Any new roles or permissions require explicit approval**; an interim design must specify least-privilege mapping and default deny rather than silently reusing `incident.edit`/`incident.review` for all ticket actions.

## 4. Database and relationship inventory

**Verified in source:** Current SQLAlchemy model families are Access, Incident, Parties, Reference, and System Health. Alembic revisions 0001–0008 form a linear sequence in source (`0001` initial frozen DDL; `0002` auth/dashboard support; `0003` incident severity/control gap; `0004` administrator incident oversight; `0005` historical intelligence entities/indicators and related protections; `0006` type-coded references/idempotent registration fields; `0007` nullable imported historical fields; `0008` persisted system-health diagnostics). This was a source-history inspection, not a migration run or database schema comparison.

| Relationship | Current persisted model | Meaning / safe reuse |
|---|---|---|
| User ↔ role ↔ permission | `AppUser`, `Role`, `Permission`, `UserRole`, `RolePermission`; `RevokedToken` | Existing identity/RBAC base. Reuse identity, but no department memberships are modeled. |
| Incident → category/subtype/source/status/branch | Incident FKs to `FraudType`, `FraudSubtype`, `IncidentSource`, `IncidentStatus`, `Branch` | Registration/reference ownership. `reporting_department` remains text. |
| Incident → financial impact | `FinancialImpact` unique incident FK; nullable Decimal fields and source currency | Exact financial amounts; current business definitions distinguish exposure/attempted/successful/actual loss/recovered. Preserve null and original currency. Outstanding loss is described as derived; do not assume it where source values are incomplete. |
| Incident ↔ entity | `IncidentEntity` composite link; `EntityAssociationHistory` | Reusable profile with incident-specific role/status/source/evidence reference/confidence/review history. Association is not proof. |
| Incident ↔ victim | `IncidentVictim` composite link and incident-specific exposure/loss/recovered/currency | Victim registry stays separate; incident linkage carries context amounts. |
| Incident ↔ indicator | `IncidentIndicator` composite link and role | Reusable indicator can participate in multiple incidents. |
| Entity ↔ indicator | `EntityIndicator` composite link | Relationship alone does not prove ownership or wrongdoing. |
| Victim ↔ indicator | `VictimIndicator` composite link | Link only under victim/indicator permissions; avoid exposing protected values. |
| Indicator secrets | `HistoricalIndicator` and `EntityIdentifier` hold encrypted values plus keyed HMAC lookup indexes | Exact matching/reuse; reveal is separately permissioned. No lifecycle edit/deactivate for historical indicators was found. |
| Incident → related incident | `RelatedIncident` links two incidents with relationship type/note/creator/time | Explicit relationship, separate from discovered shared party/indicator relationship. Preserve provenance. |
| Incident → workflow history | `IncidentStatusHistory`; incident has status and confirmation fields | Only the incident lifecycle. Must not be reused as ticket history. |
| Incident → investigation/evidence | `InvestigationNote`, `EvidenceMetadata` | Schema-level scaffolding only for noted gaps above; not operational services. |
| Application audit | `AuditLog` with actor/action/record/reference/old/new/detail | Application-written event record; do not claim database append-only enforcement or immutable audit. Avoid sensitive payloads in audit. |
| Diagnostic history | `SystemHealthRun` | Restricted operational diagnostics; unrelated to fraud case history. |

No migrations are proposed in this assessment. Any later workflow must use new forward-only Alembic revisions and preserve existing records, apply restrictive incident/ticket deletion semantics, and be tested on a verified disposable PostgreSQL target. The repository test fixture rebuilds a schema; it was not run.

## 5. Evidence and document architecture

### Current state

- Incident-level evidence metadata exists, but a secure file lifecycle was not found.
- Entity association stores an evidence *reference string*, not a file or evidence object.
- Victims contain a supporting-document reference, not a generalized document service.
- Synthetic Clari5 demonstration file parsing is in-memory and is outside the production source boundary; it is not a secure evidence repository.
- No approved document registry, classification/ACL service, parser/OCR pipeline, quarantine/malware scan, versioning, retention/hold policy, or citation-aware Knowledge Centre was found.

### Proposed design and dependencies

Treat evidence documents as first-class protected objects, separate from a ticket or incident's business status. Before implementation, management/data owners must approve evidence types, classification, purpose, legal hold, retention and access. IT/Information Security must approve storage, encryption, key management, malware scanning, file limits, network isolation, backup/restore, integrity verification and incident response.

An eventual evidence service should provide one authorized upload/read/download boundary and immutable object identity/checksum. It should bind metadata to an explicit owner relationship such as incident, association review, coordination request, or response without changing the meaning of existing records. Quarantine upload, validate content independently of file extension, scan before release, enforce size/type limits, use private storage outside the web root, check parent-record access on every operation, audit access and changes, and handle retention/legal holds. Do not expose object keys or unscanned content to a model.

Conceptual objects (proposed only):

| Object | Minimum responsibility |
|---|---|
| `EvidenceObject` | Opaque ID, private storage key, hash, detected media type, size, scan state, uploader/time, classification, retention/hold metadata, lifecycle state. |
| `EvidenceLink` | Evidence object plus owning record type/ID, purpose, source, author/time; enforce only supported owner types and verify authorization through the owning service. |
| `DocumentVersion` | For approved institutional documents: stable document identity, version, source owner, effective/retired dates, approval status, checksum and prior-version relationship. |
| `DocumentAccessGrant` | Document/version or collection scope, authorized role/department/user scope, effective period, grant source and revocation; default deny and rechecked at retrieval. |

Do not reuse current `EvidenceMetadata.storage_key` until its storage implementation, ownership semantics, authorization and retention have been established. A migration is justified only after this design is approved and implementation can guarantee backward-compatible handling of existing metadata.

## 6. Scenario-driven and configurable incident forms

### Current state

Fraud types and subtypes classify incidents; current registration uses shared fields and existing reference data. No dynamic-form templates, versioned field definitions, scenario-specific conditional schema, or template snapshot on an incident was found. The existing forms and validation should remain authoritative for the current workflow.

### Proposed target

If management confirms that scenarios require different initial details, extend the existing registration flow through versioned configuration, not arbitrary form code:

1. Maintain approved scenario/type mapping and form-template versions in a governed reference capability.
2. Define field key, label, type, requiredness, allowed values, validation, visibility rules, sensitivity, reporting use, and effective dates.
3. Validate submitted scenario fields server-side against the exact active template version.
4. Snapshot the template version and submitted structured values on the incident so later template changes do not rewrite historical meaning.
5. Separate common incident facts from scenario-specific supplemental facts. Avoid duplicating category, branch, dates, finances, parties, or indicators.
6. Provide a migration/import compatibility rule and preserve older records with unknown/unavailable fields.

**Requires management approval:** scenario taxonomy and owner; what is required at intake vs later; who can change a template; version activation and retired values; treatment of incomplete historical records.
**Requires IT / Information Security approval:** sensitive-field classification, API validation, access scope, audit, export behavior, and protection against configuration injection.

Do not make a dynamic form designer an EFM Officer capability by default. Template administration is a controlled function and must not be granted by `reference.manage` automatically without scope review.

## 7. Departmental coordination architecture

### Current demo versus operational workflow

`backend/app/services/coordination_demo.py` holds requests in a Python list guarded by a process lock; the fixture resets on backend restart. `backend/app/api/intelligence_demo.py` scopes operations to synthetic references/departments and reuses incident edit/review permission codes. It supports demo request create/list, lifecycle actions, response text, review/clarification, reassignment, overdue display, escalation draft, and audit metadata. It is neither persistent nor department-isolated, is not multi-worker safe for durable operations, and must remain visibly labeled as a demonstration. This is **verified in source**, not operational ticketing.

### Proposed deterministic workflow

Implement a separate incident-linked work item after approval. The work item status is independent of incident status and confirmed-fraud status. Keep all actions deterministic and human authorized. Suggested lifecycle is a starting point, not an approved bank process:

```mermaid
stateDiagram-v2
  [*] --> Draft
  Draft --> Submitted
  Submitted --> Assigned
  Assigned --> InProgress
  InProgress --> ResponseSubmitted
  ResponseSubmitted --> Reviewed
  ResponseSubmitted --> ClarificationRequested
  ClarificationRequested --> InProgress
  Reviewed --> Closed
  Reviewed --> Reopened
  Closed --> Reopened
```

Each assignment/reassignment, due-date change, response version, review/clarification, reopen and closure should have actor, timestamp, reason, and immutable business history. A due date being past is a derived overdue flag; it must not automatically reassign, escalate, close a ticket, or change incident status. Escalation should begin as a reviewed draft and require an authorized human action. Do not assume a department can read all parent incident information: parent incident visibility and assigned department scope must both be checked on every request/response/evidence operation.

### Conceptual data model (not migration-ready)

Reuse only established semantics: `Incident` remains parent; `AppUser` remains actor identity; `AuditLog` records minimized action metadata; `EvidenceObject` is a separately approved service; current incident status/history remain untouched. Do not turn `InvestigationNote` into a ticket or use `IncidentStatusHistory` for request transitions.

| Conceptual entity | Proposed relationship and purpose |
|---|---|
| `Department` | Approved source ID, name, effective/active state, source and sync version. Define source-of-truth and ownership before storing. |
| `UserDepartmentMembership` | User, department, membership kind, effective dates, source, approved/verified state. Needed for department-scoped access; no source/membership currently exists. |
| `CoordinationRequest` | Stable request ref; required incident FK with restrictive deletion; subject/description, priority, due timestamp, ticket status, requester, timestamps, closure reason. |
| `CoordinationAssignment` | Versioned assignment to department and optional responsible user; actor, reason, start/end, due-date changes. Preserve previous assignments. |
| `DepartmentResponse` | Append/versioned response submissions, author/time, response content, clarification linkage/status. Do not overwrite prior responses. |
| `CoordinationReview` | Reviewer and response reference, decision (accept/clarify), reason and time; enforce maker-checker in service. |
| `CoordinationEvent` | Ticket status/action history with actor, old/new state, reason, time and correlation ID. |
| `TicketEvidenceLink` | Relationship to approved evidence storage; parent ticket/response access checked through service. |
| `EscalationRecord` | Draft/approved/sent event, policy trigger, recipient, reviewer/actor, time and outcome. Never infer authority from overdue alone. |

**Requires management approval:** requester/department/coordinator/responder roles; ticket types; priorities; due-time calendars; response sufficiency; clarification/reopen/closure authority; maker-checker; reminder and escalation thresholds; nonresponse handling; records retention; performance denominator/attribution.
**Requires IT / Information Security approval:** department identity/membership feed, new least-privilege permission codes, worker/concurrency model, notifications, audit protection, storage, backup and recovery. Do not reuse the demo's process-local list or existing broad incident grants as an operational authorization design.

## 8. Knowledge Centre and AI retrieval

### Existing capability

The synthetic Intelligence endpoints in `backend/app/api/intelligence_demo.py` require authenticated user context and explicit incident/report permissions, are gated by `runtime_policy`, and call `intelligence_orchestrator` over a fixed synthetic dataset. The local model is optional and loopback-oriented. Python validates bounded plans, executes calculations and supplies evidence; the model does not query PostgreSQL. The model's output is an interpretation, while backend calculations remain authoritative. This is **synthetic source retrieval and planning only**.

No live incident retrieval through the Intelligence assistant, approved policy corpus, document search/index, RAG pipeline, document ACLs, source-version retrieval, or Knowledge Centre was found. Existing incident/entity/victim APIs are database-backed but are not currently unified as an AI source adapter. This is not a reason to grant AI raw DB access.

### Proposed retrieval flow

```mermaid
sequenceDiagram
  participant E as Employee
  participant API as Authenticated FastAPI
  participant ACL as Permission and record-scope services
  participant R as Approved source adapters
  participant P as Deterministic Python analytics / retrieval
  participant L as Optional local language model
  E->>API: Question and bounded conversation reference
  API->>ACL: Resolve identity, permissions, department/document scope
  ACL-->>API: Allowed capabilities and sources
  API->>R: Request only authorized source records
  R->>P: Minimized authorized data and stable references
  P-->>API: Validated facts, calculation, citations, limitations
  API->>L: Only minimized authorized evidence (when policy permits)
  L-->>API: Bounded interpretation/draft
  API->>API: Validate output and source claims; audit metadata
  API-->>E: Facts, interpretation, citations, time, limitations
```

**Proposed design:** Keep the local model behind the application service. Authorization must be applied before source content enters prompts and be rechecked for linked citations/details. Each source adapter should return source identity, retrieval time, source record reference, classification, freshness and reliability metadata. Facts/calculations and citations originate from backend retrieval; the model may summarize only that minimized material. Unsupported, unavailable or unauthorized information should be stated/omitted, not inferred. No arbitrary SQL, Python, shell, direct model database connection, or external model API.

For institutional documents, register owner, classification, version/effective dates, approval/withdrawal, checksum, retention, ACL and citation location. Index only approved documents; document ACL filtering precedes retrieval; withdrawal/revocation must remove or deny stale chunks; tests must prove no cross-scope excerpts or citations. Prompt injection in documents is untrusted data and cannot change policy, tools or access checks.

**Requires management approval:** which policies/procedures are authoritative, document owners, eligible record categories, accepted AI use cases, employee conversation retention, and human approval of management outputs.
**Requires IT / Information Security approval:** model artifacts/license, host isolation, secrets, network, encryption, model service hardening, document scanner/parser sandbox, index storage, logging/retention, incident response, and retrieval ACL implementation.

### Source boundaries

| Source | Current status | Target handling |
|---|---|---|
| EFM-FIR incidents/profiles/indicators | Existing authenticated modules; Intelligence uses only fixed fixture today | Application-service readers that enforce existing permissions and any approved department/data scope before retrieval. |
| Institutional policies/procedures | No document collection/retrieval service found | Approved, versioned, classified registry and permission-filtered retrieval; later phase. |
| Department request/response history | Synthetic process-local demo only | Read only after durable workflow and scope model exist; source citations retain ticket event/version. |
| Clari5 | Repository instruction explicitly excludes dependency/integration | No adapter or connectivity in this design. Any future override is a separate approval and scope change, not implied here. |
| External/public content | Not an approved EFM source | Exclude from protected answer evidence unless separately approved and provenance/licensing controlled. |

## 9. Proposed product architecture and reuse decisions

Keep the existing frontend, backend, authentication, PostgreSQL and modular-monolith deployment. Do not add microservices, queues, vector databases, or a new authentication system by default.

| Capability | Authoritative owner | Recommended integration |
|---|---|---|
| Incident create/edit/status/confirmation | Incident Registry + incident service | Continue using existing API; new ticket actions reference incident ID and do not duplicate incident fields/status. |
| Entity profiles and incident roles | People & Organizations services | Reuse profile/association IDs; preserve role/status/evidence/confidence history. |
| Victim/customer records | Victim Registry services | Reuse victim IDs only under victim-specific authorization and privacy; keep separate from entities. |
| Indicators and exact-match history | Historical indicator registry + Historical Intelligence | Reuse encrypted/HMAC indicator identity and join relationships; never create a second identifier store. |
| Reporting and exports | Reports & Analytics | Reuse deterministic query/report services for assistant results; Intelligence adds language, evidence and explanation, not a second report engine. |
| Audit | Existing audit service/table | Add minimized events through the same service; separately approve integrity/retention controls. |
| Department work | Proposed Coordination Engine | A new deterministic domain capability, linked to incidents, not incident status/note reuse; implementation gated. |
| Evidence documents | Proposed shared evidence service | One private file lifecycle shared by incidents, association reviews, tickets and approved knowledge docs, with owner-specific ACL checks. |
| Scenario forms | Proposed versioned form configuration | Extend registration, do not create a second incident-entry page; snapshot schema version and values. |
| AI assistant | Existing synthetic orchestrator; future application-service orchestrator | One assistant/API pipeline. Backend authorizes, retrieves, calculates, validates evidence; optional model summarizes or plans within bounded schemas. |
| Knowledge Centre | Proposed document registry/retrieval service | A source capability used by assistant, not an unrelated document portal or AI-only copy. |

## 10. Key risks and controls

| Risk | Evidence / consequence | Required control or decision |
|---|---|---|
| Confusing demo state with business operation | Coordination is process-local; analytics uses a fixed synthetic fixture | Persistent “synthetic demo” disclosure, no live-source claims; keep production features off until independently implemented and tested. |
| Department overexposure | Five roles have no department membership/scope | Approve source of membership; backend check parent incident plus department scope for every read/write; default deny. |
| Evidence metadata mistaken for a working vault | Model stores storage key but no file service was found | Do not accept sensitive uploads until secure store, scanning, authorization, retention and recovery exist. |
| Incident/ticket status conflation | Incident has its own controlled status history; demo has ticket states | Separate status enums, tables, transitions, review and audit; no automatic incident status change from ticket. |
| AI disclosure or hallucinated evidence | Current model is optional and operates on synthetic minimized results; future sources broaden sensitivity | Authorization before retrieval, bounded schema, deterministic calculation, source IDs from service, cite only authorized records, validate claims and abstain. |
| Misleading approval/closure semantics | Current review grant does not encode all maker-checker/closure policy | Approve process and reviewer separation before operational use; log reasons and immutable transition history. |
| Form changes reinterpret historical facts | No form-template versioning today | Version templates; retain submitted schema version/snapshot; migration and import policy. |
| Incomplete records look complete | Imports deliberately permit null source values | Preserve nulls, show missing separately from zero, do not synthesize values; approve field-specific completion policy. |
| Audit integrity overstated | `AuditLog` is application-written, not DB-enforced append-only | Security review of writer privileges, external/tamper-evident sink, monitoring, retention, and access separation before certification. |
| UAT or database safety assumed | Latest acceptance report did not verify local DB/browser; no UAT deployment | Confirm environment/database/backup/release via authorized runbook; never infer environment from name. |
| Scope conflict on Clari5 | Repository guidance says no integration; prior product proposal includes Clari5 | Keep excluded. A scope amendment, vendor, data-owner and security review would be required before any future connector. |

## 11. Dependency-ordered roadmap

This sequence is a proposal, not an approved schedule. Each gate should be accepted before the dependent implementation begins.

| Step | Scope | Exit evidence / gate | Classification |
|---|---|---|---|
| 0. Current-state audit | This document plus earlier workflow/access/security assessments | EFM-FIR owner accepts source-grounded ownership and gaps | Completed as documentation; no source behavior changed |
| 1. Business decisions | Define scenarios, departments, request lifecycle, assignments, due dates, review/closure, escalation, evidence/data retention, knowledge sources | Named owners and recorded management decisions | Requires management approval |
| 2. Security and data design | Department membership source, scope permissions, evidence classification/ACL, model/data flow, audit integrity, retention and threat model | IT/IAM/DBA/Information Security and data-owner sign-off | Requires IT / Information Security approval |
| 3. Shared evidence service | Quarantine, private storage, scanning, metadata, authorization, audit, lifecycle and migration strategy | Synthetic file lifecycle tests, access denial, restore and retention behavior | Proposed; no current service |
| 4. Department reference and durable coordination | Department source/membership plus incident-linked requests, assignment/response/event history and transactional audit | New forward migration tested on verified isolated PostgreSQL; department-isolation and maker-checker UAT | Proposed; migration likely required after approval |
| 5. Scenario form versioning | Approved taxonomy and templates integrated into Incident Registry; server validation and historical snapshot | Schema-version compatibility, accessibility, import/legacy tests | Proposed; data migration may be needed after design |
| 6. Operational reviews/escalation | Human-owned reminders, escalation draft/approval and closure controls | Rule/timezone/recipient approval; no auto-close/reassign; audited tests | Proposed, dependent on step 4 |
| 7. Knowledge Centre | Approved document registry, version/ACL, parser quarantine, retrieval and citations | Document owner acceptance; permission revocation and injection tests | Proposed; dependent on step 3 and step 2 |
| 8. Authorized Intelligence integration | Add source adapters for approved live EFM and Knowledge Centre services; preserve same response contract and audit | Source reconciliation, citations, all-role denial/allow tests, latency and model-off fallback | Proposed; dependent on 3–7 where applicable |
| 9. Controlled UAT | End-to-end user acceptance, ops runbooks, backups, restore, monitoring and rollback | Positively identified UAT, verified backup, approvals and signed acceptance | Not verified / requires release approval |

Do not execute migrations until both the approved domain design and verified disposable test database are available. Existing migration/test docs describe destructive schema fixtures; safe database verification is a prerequisite.

## 12. Reusable existing services and explicit non-goals

Reuse existing incident, entity, victim, indicator, reference, JWT/RBAC, audit, reporting, business-time, encrypted-field and local-model service boundaries. Reuse is conditional on checking caller authorization and purpose; matching database fields does not itself authorize cross-purpose access.

Do not:

- Integrate with or replace Clari5 under the current repository boundary.
- Treat synthetic coordination as durable or production workflow.
- Treat `assigned_officer_id`, `InvestigationNote`, or `EvidenceMetadata` as complete workflows.
- Mix victim/customer records with suspected/associated parties.
- Treat an entity/identifier relationship as ownership or guilt.
- Treat descriptive frequency or model interpretation as causation or proven fraud pattern.
- Use model output to approve, confirm, assign, notify, escalate, close, or update official records.
- Add roles, grants, forms, document corpus, data sources, or new infrastructure without approval and evidence of need.

## 13. Verification record and limits

This increment inspected repository guidance, Git branch/working-tree/head, current route mounting, frontend navigation/routes, permission catalog/dependencies, SQLAlchemy models, migration revision chain/source, incident services and status transitions, synthetic Intelligence/coordination implementation, and existing architecture/UAT/status documents. No database, deployment server, UAT, production source, or secret configuration was accessed. No tests, migrations, builds, or runtime checks were run because this deliverable is an architecture audit and no application behavior changed. `git diff --check` is to be run for the documentation changes before delivery.

Source-grounded implementation state:

- **Implemented in source:** incident registry and status/confirmation operations; profile/indicator associations; protected data fields and role checks; audit service; reports; synthetic intelligence planner/analytics; optional local model; system health.
- **Partial / not a complete workflow:** officer/department fields; investigation-note/evidence metadata models; application audit protection; model-backed synthetic natural-language planning; source-level local demo guard.
- **Demonstration only:** fixed synthetic incident analytics, process-local coordination requests, synthetic report import and optional AI answer interpretation.
- **Not implemented in source:** durable department coordination, department membership, task inbox/assignment history, operational note/evidence API, secure file lifecycle, scenario-driven form templates, institutional Knowledge Centre, live-data AI adapter, document ACL retrieval, training/fine-tuning lifecycle.
- **Runtime not verified in this increment:** deployed route behavior, live login, current PostgreSQL schema, UAT server identity, browser role behavior, model quality, migration execution, and any production/UAT data flow.

## Source index

- Repository policy and boundaries: [`AGENTS.md`](../../AGENTS.md)
- API router registration and demo loopback/API root guard: [`backend/app/main.py`](../../backend/app/main.py)
- JWT, active-user, token-revocation and permission dependencies: [`backend/app/api/deps.py`](../../backend/app/api/deps.py)
- Role and permission catalog: [`backend/app/core/permissions.py`](../../backend/app/core/permissions.py)
- Authoritative incident and history models: [`backend/app/models/incident.py`](../../backend/app/models/incident.py)
- Entity, victim, indicator and association models: [`backend/app/models/parties.py`](../../backend/app/models/parties.py)
- Reference models: [`backend/app/models/reference.py`](../../backend/app/models/reference.py)
- User/role models: [`backend/app/models/access.py`](../../backend/app/models/access.py)
- Incident routes and service: [`backend/app/api/incidents.py`](../../backend/app/api/incidents.py), [`backend/app/services/incidents.py`](../../backend/app/services/incidents.py)
- Synthetic Intelligence API and coordination boundaries: [`backend/app/api/intelligence_demo.py`](../../backend/app/api/intelligence_demo.py), [`backend/app/services/coordination_demo.py`](../../backend/app/services/coordination_demo.py)
- Frontend routes and sidebar ownership: [`frontend/src/App.tsx`](../../frontend/src/App.tsx), [`frontend/src/components/navigation.ts`](../../frontend/src/components/navigation.ts)
- Existing end-to-end process assessment: [`END_TO_END_BUSINESS_PROCESS_ASSESSMENT.md`](../../END_TO_END_BUSINESS_PROCESS_ASSESSMENT.md)
- Coordination conceptual model: [`COORDINATION_PERSISTENCE_DESIGN.md`](COORDINATION_PERSISTENCE_DESIGN.md)
- Synthetic Intelligence extension boundaries: [`README.md`](README.md)
- Current MVP1/UAT verification caveats: [`MVP1_FINAL_ACCEPTANCE_AND_UAT_REPORT.md`](MVP1_FINAL_ACCEPTANCE_AND_UAT_REPORT.md)
- Forward work plan: [`IMPLEMENTATION_ROADMAP.md`](IMPLEMENTATION_ROADMAP.md)
