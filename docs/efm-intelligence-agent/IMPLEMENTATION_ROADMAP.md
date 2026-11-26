# Implementation Roadmap — EFM Intelligence Agent

**Planning basis:** assessment as of 26 November 2026. Timeline is indicative and depends on approvals, infrastructure and resource availability.

## 1. Phase overview

| Phase | Indicative duration | Main deliverables | Exit gate |
|---|---:|---|---|
| 1. Existing-system assessment | 1–2 weeks | Current-state architecture, code/data map, business gaps, security observations | EFM and IT validate baseline |
| 2. Documentation and architecture | 1–2 weeks | Target architecture, threat model, proposal, access matrix, data/retention decisions | Architecture and security design approval |
| 3. AI foundation | 2–3 weeks | Isolated local runtime, model evaluation, secure API prototype, basic assistant UI using synthetic data | Model/runtime and API security gate |
| 4. Knowledge intelligence | 2–3 weeks | Approved-source ingestion, ACL-aware retrieval, citations and deletion/version lifecycle | Document owner and security acceptance |
| 5. Business intelligence | 2–4 weeks | Deterministic registry assistant, historical similarity; ticket/communication support only after workflow design | EFM functional acceptance |
| 6. Security and testing | 2–3 weeks | Access, injection, leakage, accuracy, performance, resilience and audit evidence | Information Security and test sign-off |
| 7. UAT and deployment readiness | 1–2 weeks | UAT, runbooks, backup/restore, rollback, support and release evidence | Formal production change approval |

A limited pilot estimate of 10–16 weeks is a planning range, not a commitment. Parallel work may shorten calendar time; new ticketing workflow, procurement or infrastructure work may extend it.

## 2. Detailed milestones and dependencies

### Phase 1 — Existing system assessment
- Confirm the deployed commit and environment differ or align with repository source.
- Map API, database, permissions, UI and operational deployment.
- Confirm incident data dictionary and definitions.
- Confirm whether any separate ticketing platform exists outside the inspected repository.
- Record limitations and unresolved ownership decisions.

**Dependency:** repository and system owner access.

### Phase 2 — Documentation and architecture
- Approve use cases and non-goals.
- Define AI permission codes and role mapping.
- Define data classification and allowed fields.
- Decide document owners, source approval and retention.
- Complete threat model, network zones, service identities and audit design.
- Benchmark plan and model/license evaluation criteria.

**Dependency:** EFM, IT, Information Security, DBA, infrastructure and data owners.

### Phase 3 — AI foundation
- Provision isolated non-production compute.
- Approve runtime and exact model artifact.
- Verify provenance, license and hash.
- Implement bounded local inference client and service health.
- Integrate through existing authenticated API boundary.
- Implement quotas, timeouts, kill switch and safe error handling.
- Demonstrate synthetic question/answer only.

**Exit:** no external transmission; all existing roles denied/allowed as approved; runtime isolated.

### Phase 4 — Knowledge intelligence
- Select approved policy/procedure documents.
- Implement parser sandbox, malware scanning and source provenance.
- Add classification/ACL metadata and version lifecycle.
- Build retrieval index and source citations.
- Test access revocation and deletion propagation.
- Evaluate injection resistance.

**Exit:** every returned excerpt is authorized and traceable.

### Phase 5 — Business intelligence
- Implement deterministic query intents and approved metrics.
- Reconcile results against known synthetic datasets.
- Implement historical similarity with explainable attributes.
- Add communication drafting templates.
- Design and separately approve the departmental ticket workflow before ticket-specific capabilities.
- Do not add autonomous actions.

**Exit:** business definitions, outputs and references accepted by EFM.

### Phase 6 — Security and testing
- Threat-led testing, role isolation, PII leakage, prompt injection and malformed output.
- Validate citation accuracy and abstention.
- Load/resource testing and resilience.
- Dependency/model vulnerability and license review.
- Audit and retention verification.

**Exit:** no unresolved critical/high security issue; approved residual risks documented.

### Phase 7 — UAT and deployment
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

Recommended first milestone: a synthetic-data feasibility pilot demonstrating (a) local inference on an isolated bank-controlled host, (b) one deterministic incident count/category query through existing EFM-FIR authorization, (c) one approved synthetic policy document with citation, and (d) denial of unauthorized retrieval for all five existing roles. No schema migration, production data, ticket mutation, Clari5 integration or external communication.
