# Proposal for the Development and Implementation of an AI-Powered Enterprise Fraud Incident Intelligence and Coordination Assistant at Wegagen Bank

**Submitted for review by:** Head of Enterprise Fraud Management, CIO, IT Management, Information Security and Senior Management  
**Date:** 26 November 2026  
**Status:** Concept proposal — subject to feasibility, risk, architecture and budget approval

## 1. Executive Summary

This proposal seeks approval to assess and pilot an AI-powered assistant that enhances Wegagen Bank's existing Enterprise Fraud Management – Fraud Incident Registry (EFM-FIR). The proposed EFM Intelligence Agent would help authorized employees retrieve institutional fraud information, summarize historical records, prepare departmental communications and produce management intelligence.

The proposal is deliberately an extension, not a replacement. EFM-FIR remains the centralized registry for confirmed fraud incidents and related historical intelligence. Clari5 remains the bank's existing fraud monitoring and detection platform. The proposed assistant does not monitor transactions, generate real-time fraud alerts or block transactions.

The proposed system would use a locally hosted model within bank-controlled infrastructure, with existing EFM-FIR authentication and backend authorization, validated data services, source citations, audit controls and mandatory human review for consequential actions.

Approval is requested initially for a controlled feasibility and design pilot using synthetic data. No production data access, production deployment, new database schema, model procurement or external communication is requested at this stage.

## 2. Background and Existing EFM-FIR Environment

The inspected EFM-FIR repository uses React 18, TypeScript, Vite, Python FastAPI, SQLAlchemy 2, PostgreSQL, Alembic and Pydantic 2. It currently provides incident registration and review, historical import, incident search and detail, dashboards, reports, historical intelligence, people/organization profiles, victim records, protected indicator search, user and role administration, reference data, audit history and system health.

The current roles are System Administrator, EFM Manager, EFM Supervisor, EFM Officer and Read-Only EFM User. Backend permission dependencies enforce access; frontend route visibility is supplementary.

The repository's business-process assessment identifies an important limitation: EFM-FIR does not yet implement a complete departmental ticketing and coordination lifecycle. Assignment fields and investigation/evidence metadata models do not constitute a functioning workflow. There is no complete department assignment, responder submission, clarification, due-date, escalation or departmental response-performance capability.

## 3. Business Challenges and Opportunities

The proposed opportunity is to reduce the effort required to locate and interpret historical records, prepare consistent communications and compile management summaries. The assistant may also help identify missing details in information requests and present historical patterns for analyst review.

The coordination opportunity requires a prior business-process decision: departments, coordinators, responders, ownership, due dates, response states, evidence handling, service expectations and escalation authority must be defined before AI can assist a real ticket lifecycle.

These are opportunities for evaluation, not quantified or guaranteed benefits.

## 4. Proposed Solution

Introduce a controlled AI capability within the existing EFM-FIR experience. The existing API remains the trust boundary. It authenticates the user, resolves permissions and invokes narrowly scoped AI services. Deterministic database services provide statistics; retrieval-augmented generation provides contextual answers from approved documents and authorized historical records. A bank-hosted model performs language tasks without transmitting confidential information to public AI services.

AI output is clearly marked as a draft or analytical aid. Users verify sources and approve any consequential next step.

## 5. Strategic Objectives

- Improve authorized access to institutional fraud knowledge.
- Support consistent, evidence-based incident analysis.
- Reduce manual effort in preparing routine communication drafts.
- Improve management visibility through validated and explainable metrics.
- Preserve confidentiality, role boundaries, accountability and human decision-making.
- Extend EFM-FIR without displacing Clari5 or changing its detection responsibilities.

## 6. Proposed AI Capabilities

### 6.1 Fraud Registry Assistant
Natural-language questions about registered records, categories, channels and periods. Counts and comparisons are computed by deterministic, reviewed SQL/service functions. Responses include filters, period, as-of timestamp, denominator where relevant and record references. Only records the user is authorized to access are included.

### 6.2 Ticketing and Follow-up Assistant
After a separately approved coordination workflow is implemented, the assistant may summarize assignments, identify missing request information, draft reminders, summarize pending responses and recommend follow-up. It must not send, assign, reassign, escalate or close work automatically.

### 6.3 Cross-Department Communication Assistant
Draft formal requests, clarification letters and reminders for branches and relevant departments from verified case context. Recipients, deadlines, requested actions and factual claims must come from authorized records or user-confirmed inputs. The assistant must identify missing information instead of inventing it.

### 6.4 Historical Fraud Intelligence Assistant
Find similar recorded incidents and summarize repeated methods, channels, categories and recorded control weaknesses. Similarity is not proof of common actors, causation, guilt or a confirmed emerging threat. Human analysts validate interpretation.

### 6.5 Management Intelligence Assistant
Produce validated period comparisons, outstanding work and response metrics when the underlying workflow supports them. Every metric must define its population, filters, date basis, denominator, time zone, currency treatment and exclusions.

### 6.6 Fraud Knowledge Assistant
Answer from approved policies, procedures, control documents and selected professional guidance. Citations must include source title, version/effective date and page or section. External guidance must be distinguished from bank-approved policy and must not be presented as binding bank instruction.

## 7. Business Value and Expected Benefits

Potential benefits to be tested include faster retrieval of relevant historical information, more consistent communication drafts, improved analyst access to approved knowledge, reduced manual compilation of selected reports and clearer visibility of recurring recorded patterns.

No monetary savings, staffing reduction, fraud-loss reduction or guaranteed productivity improvement is asserted. A baseline study and pilot evaluation should establish whether benefits are measurable.

## 8. Relationship with Clari5

Clari5 remains the bank's existing fraud monitoring and detection platform. EFM-FIR records confirmed fraud incidents and preserves historical information. The AI extension helps authorized staff interpret EFM-FIR records and approved knowledge.

The pilot should not connect to Clari5, consume transaction streams, create alerts, or interfere with its operation. Any future reference to a Clari5 alert should use an already approved EFM-FIR reference field or a separately approved integration decision.

## 9. Proposed System Architecture

The browser communicates only with the existing EFM-FIR API. The API validates the existing JWT and permissions before calling AI orchestration services. Structured questions are routed to deterministic analytics functions. Document questions use ACL-filtered retrieval over approved sources. A private inference runtime receives only minimized context. The response is validated, cited and returned as a draft.

The model has no direct database credentials, shell access, unrestricted network access or permission to invoke arbitrary tools. A dedicated read-only database identity or approved views should be used by analytics services. The production architecture and whether inference is colocated or separately hosted remain subject to infrastructure review.

## 10. Information Security and AI Governance

The design will use ISO/IEC 27001:2022, ISO/IEC 42001:2023, NIST AI RMF, NIST CSF and relevant OWASP guidance as design references. This is not a claim of certification or compliance.

Mandatory controls include bank-controlled model execution, least privilege, reuse of existing authentication, server-side authorization, TLS, encryption at rest where applicable, managed secrets, prompt-injection controls, ACL-filtered retrieval, data minimization, safe logging, retention rules, model/dependency patching, audit and human approval.

AI output must not make final fraud, disciplinary, legal, customer-impact or control-effectiveness decisions.

## 11. Implementation Methodology and Timeline

The proposed sequence is:
1. Existing-system and data-access assessment.
2. Architecture, threat model, business requirements and governance approvals.
3. Synthetic-data feasibility pilot for local inference and secure API integration.
4. Approved-document retrieval and source citations.
5. Read-only registry analytics and historical similarity.
6. Coordination-workflow design and implementation only after business approval.
7. Security, quality, performance and user acceptance testing.
8. Formal production readiness and change approval.

A provisional planning range is **10–16 weeks for a limited pilot and evaluation**, assuming timely access to infrastructure and named reviewers. This is an estimate, not a delivery commitment. A full coordination workflow, production hardening or procurement may require additional time. The detailed schedule is in `IMPLEMENTATION_ROADMAP.md`.

## 12. Required Resources

- EFM business owner and fraud subject-matter reviewers.
- Application owner and backend/frontend developers.
- AI/ML engineer or technical specialist.
- Database administrator.
- Infrastructure and network administrator.
- Information Security and privacy/data-governance reviewers.
- UAT users and test coordinator.
- Approved local AI compute capacity and storage.
- Approved synthetic test data and knowledge documents.

## 13. Cost Considerations

Costs are not estimated because model choice, licensing, compute availability, support arrangements, storage, backup, network and staffing have not been confirmed. The feasibility study should compare reuse of existing infrastructure (only if capacity and isolation permit) against a dedicated AI host, including hardware, power, cooling, support, security monitoring, model lifecycle and staff time.

Open-weight does not automatically mean unrestricted use or zero total cost. Model license, acceptable use, redistribution, attribution and commercial/internal deployment conditions must be reviewed for the exact version.

## 14. Expected Deliverables

- Current-state architecture and gap assessment.
- Approved target architecture and threat model.
- Data classification, access matrix and retention proposal.
- Synthetic-data local inference proof of concept.
- Secure API integration prototype.
- Validated read-only registry analytics demonstration.
- Approved-document retrieval and citation demonstration.
- Test evidence, risk register and pilot evaluation.
- Production-readiness and cost assessment.
- Separate coordination-workflow requirements and design, if approved.

## 15. Key Performance Indicators

Pilot KPIs should be measured against a baseline and include:
- Answer correctness on a bank-approved synthetic question set.
- Percentage of factual answers with valid record/document citations.
- Unauthorized retrieval attempts denied.
- Incorrect or unsupported factual assertions.
- Analyst review/acceptance rate of generated drafts.
- Median and 95th-percentile response time.
- Inference availability and resource utilization.
- Prompt-injection test pass rate.
- Percentage of outputs correctly labeled as draft/advisory.
- Reconciliation accuracy of reported statistics.

Targets should be agreed before UAT, not retrospectively selected to claim success.

## 16. Risks and Mitigation

Principal risks include disclosure of confidential data, excessive permissions, hallucinated facts, prompt injection, misleading statistical comparisons, model unavailability, hardware contention, model licensing, incomplete departmental workflow and overreliance on AI. Proposed mitigations and accountable owners are recorded in `RISK_REGISTER.md`.

## 17. Governance and Ownership

Proposed accountable business owner: Enterprise Fraud Management. Proposed technical owner: application/IT management. Information Security owns security review and control acceptance; infrastructure owns host/network operations; data/document owners approve knowledge sources and retention; model owner maintains model provenance, evaluation and change control. These are proposed assignments and require management confirmation.

A model change, prompt/template change affecting material behavior, new data source, permission change or new AI action must pass documented review and testing.

## 18. Pilot Implementation

The first pilot should:
- Use synthetic incidents and synthetic approved-style documents only.
- Use one bank-approved local model and a restricted inference host.
- Demonstrate one or two registry questions through deterministic analytics.
- Demonstrate one document question with source citations.
- Demonstrate role-denial tests across the existing roles.
- Avoid write operations, department users, external communications and Clari5 integration.
- Be isolated from production and use no production credentials or records.

## 19. Recommendations and Management Approval Requested

Management is requested to:
1. Approve a time-boxed feasibility/design pilot only.
2. Nominate EFM business owner, IT technical owner, Information Security reviewer and data/document owners.
3. Authorize synthetic-data testing and a non-production isolated environment.
4. Direct infrastructure to assess dedicated AI compute and network isolation.
5. Direct legal/procurement/security review of model provenance and license.
6. Approve development of detailed requirements for the missing departmental coordination workflow as a separate workstream.
7. Require architecture, security, UAT and change approvals before any production data access or deployment.

**No production deployment, production-data ingestion, schema migration, public AI service or autonomous business action is requested or implied by this proposal.**
