# Security and Governance — EFM Intelligence Agent

**Status:** Proposed control baseline; subject to bank Information Security, privacy, architecture and business approval.

## 1. Security objectives

Protect the confidentiality, integrity and availability of EFM-FIR information while preventing AI output from being mistaken for verified evidence or an authorized decision. Apply least privilege, separation of duties, traceability, data minimization and fail-closed authorization.

ISO/IEC 27001:2022, ISO/IEC 42001:2023, NIST AI RMF, NIST CSF and OWASP guidance are design references only. This document does not claim certification, audit conformity or regulatory compliance.

## 2. Data classification

The bank's approved classification scheme takes precedence. The following is a provisional handling map to be confirmed by data owners:

| Data class | Examples | Proposed handling |
|---|---|---|
| Public / approved external | Published professional guidance | May be indexed after license/source review |
| Internal | Approved internal procedures | Authenticated retrieval; role and document ACL |
| Confidential | Incident narratives, departmental correspondence, investigation notes | Restricted retrieval; minimized prompt context; no public AI |
| Highly restricted / personal | Customer identifiers, account/card/contact details, victim PII, evidence | Exclude from embeddings by default; reveal only through existing explicit permissions and approved use case |
| Secrets / credentials | JWT secrets, encryption keys, passwords, service credentials | Never send to model, prompts, index, audit payload or logs |

The precise classification labels and retention periods require bank policy-owner approval.

## 3. Authentication and authorization

- Reuse EFM-FIR JWT bearer authentication and active-user checks.
- Reuse server-side permission resolution; UI visibility is not authorization.
- Add narrow AI permissions only after EFM role owners approve a permission-to-role matrix.
- Check permission on every request, every source retrieval, every citation expansion and every proposed action.
- Apply record-level and document-level ACLs before retrieval; do not rely on prompt instructions to protect data.
- Recheck access before returning source links or excerpts.
- Do not grant the model an identity with broad application or database access.
- Departmental access requires a separately approved department membership and assignment-scope model; current five roles do not define this.

## 4. Encryption and secrets

Use bank-approved TLS for browser/API and service-to-service traffic. Protect PostgreSQL, backups, document storage, model artifacts and indexes at rest under bank cryptographic standards. Store JWT, field-encryption, HMAC, database and service credentials in an approved secret store or protected service configuration. Do not hardcode secrets or place them in source control.

The existing application has encrypted sensitive fields and HMAC exact-match lookup. AI must preserve those boundaries. Key rotation must follow a tested re-encryption/index strategy; never rotate keys casually where existing encrypted records depend on them.

## 5. AI threat model

| Threat | Example | Required control |
|---|---|---|
| Prompt injection | A retrieved document tells the model to disclose other records | Treat retrieved text as data, delimit and label it, ignore instructions within it, enforce authorization outside the model |
| Cross-user leakage | Cached answer from another user's session | User/permission scoped cache keys or no shared response cache; reauthorize every source |
| RAG poisoning | Malicious or unapproved document indexed as policy | Source owner approval, provenance, integrity hash, quarantine and version control |
| Hallucination | Invented incident, amount, deadline or policy | Deterministic facts, citations, output validation, abstention and human review |
| SQL/tool abuse | Model emits destructive SQL or commands | No model-generated SQL execution, shell or unrestricted tools |
| Sensitive data exposure | PII included in prompts/logs/embeddings | Data minimization, field-level authorization, redaction, exclusions and log controls |
| Model supply-chain compromise | Tampered model file or vulnerable runtime | Approved source, hash/signature verification, license/SBOM, scanning and patching |
| Denial of service | Large prompts or parallel inference exhaust RAM/GPU | Request size limits, concurrency/queue caps, timeouts, quotas and monitoring |
| Overreliance / automation bias | Staff accept unsupported recommendation | Draft/advisory labels, mandatory review and training |
| Model drift | New version changes answer behavior | Version pinning, evaluation suite, approval and rollback |

## 6. Prompt-injection and context controls

- System/developer instructions are controlled by the application, not retrieved content.
- User prompts, uploaded files, database narratives and retrieved documents are untrusted.
- Never permit a retrieved source to alter tools, authorization, policies or model system instructions.
- Use a constrained task template and pass only the minimum authorized evidence.
- Do not expose unrestricted function calling. Any future tool must be allowlisted, typed, parameter-validated, permission-checked and independently audited.
- Use output schemas and reject malformed, overlong or unsupported content.
- Test direct, indirect, multilingual, encoded and multi-document injection cases.
- Retrieval content cannot request credential disclosure, broader search, policy override or external transmission.

## 7. AI audit logging

Record, subject to bank policy:
- authenticated actor and role/permission context identifier;
- request ID, timestamp, capability and outcome;
- model/runtime/version and prompt-template version;
- data source/document IDs and version references;
- query intent and validated filter metadata;
- citation validation outcome;
- human approval/rejection and any subsequent application action reference.

Do not routinely log full raw prompts, full model responses, full documents, customer identifiers, passwords, tokens or key material. Define redaction, access, retention, export and deletion controls. Existing `audit_logs` are application-written and are not documented as database-level append-only/tamper-evident; assess independent log forwarding or protected audit storage.

## 8. Human oversight and prohibited actions

AI may suggest, summarize or draft. It must not:
- confirm or reverse fraud;
- assign or reassign a department/officer;
- send a communication;
- escalate a task;
- modify incident data;
- approve evidence or a control finding;
- close or reopen an incident;
- make customer, legal, disciplinary or regulatory determinations.

Where an approved workflow eventually permits a human to accept a draft or action, require explicit confirmation, show the source context, identify changes, validate permissions again and record the approver. A model response is never itself approval.

## 9. Knowledge and document governance

Each indexed source requires owner, classification, version, effective date, approval status, source location, checksum, retention category and access rules. Index only approved documents. Withdrawn or superseded documents must be removed or clearly versioned; retrieval must not silently present obsolete guidance as current. External ACFE/COSO or other professional materials require license and copyright review before storage or embedding.

## 10. Data retention and deletion

Define separate schedules for prompts, responses, feedback, source excerpts, embeddings, index metadata, audit events, model logs and uploaded documents. Do not assume embeddings are non-sensitive: they may encode confidential source information. Deletion and access revocation must propagate to indexes, caches, replicas and backups according to approved policy. Retain only what is necessary for audit and operational purposes.

## 11. Model governance and lifecycle

Maintain an inventory of model/runtime names, versions, hashes, licenses, source, quantization, context limits, intended use, known limitations, evaluation results, owners and deployment locations. Pin versions. Re-evaluate after model, prompt, embedding model, retrieval, document corpus or permission changes. Patch runtime/dependencies through controlled change management. Define rollback to a previously evaluated artifact.

## 12. Incident response

AI-specific incident playbooks should cover suspected data leakage, unauthorized retrieval, prompt injection, compromised model artifact, malicious document ingestion, unsafe output, inference outage and audit failure. Preserve relevant metadata, disable the affected capability, revoke service credentials if needed, contain network access, notify designated owners and investigate without copying sensitive prompts into uncontrolled channels.

## 13. Security testing

Test:
- unauthenticated and expired-token access;
- every existing role and proposed AI permission;
- record-level/document-level cross-scope retrieval;
- direct/indirect prompt injection;
- malicious PDF/Office/document content and parser limits;
- citation fabrication and stale-source retrieval;
- PII leakage in prompts, responses, logs, caches and embeddings;
- output schema and content validation;
- SQL/command execution attempts;
- service-to-service TLS and firewall boundaries;
- model artifact integrity, dependency scanning and patch rollback;
- audit completeness, access and retention;
- backup restore, index rebuild and AI disablement.

Use synthetic data only until separate written approval for any controlled data testing.

## 14. Production approval gates

Production requires documented approval from EFM business owner, application/IT owner, Information Security, infrastructure/network, database, data/document owners, privacy/legal/procurement where applicable, change management and UAT signatories. Required evidence includes threat model, access matrix, data flow, DPIA/privacy assessment if required, license review, model evaluation, security test report, performance/resource evidence, backup/restore, monitoring, incident playbook, rollback and operational support ownership.
