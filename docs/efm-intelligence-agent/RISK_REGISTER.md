# Risk Register — EFM Intelligence Agent

**Assessment date:** 26 November 2026  
**Scale:** Initial qualitative rating (Low / Medium / High / Critical). Final likelihood/impact and risk appetite must be assigned by the bank.

| ID | Risk | Initial rating | Owner (proposed) | Mitigation / treatment |
|---|---|---|---|---|
| R-01 | Confidential incident/customer data disclosed to unauthorized user | Critical | Information Security + EFM data owner | Reuse backend auth, explicit AI permissions, record/document ACL before retrieval, field minimization, deny-by-default tests |
| R-02 | Public AI service receives confidential bank data | Critical | IT architecture + Information Security | Local bank-controlled inference only; network egress restrictions; inspect telemetry and dependencies |
| R-03 | AI hallucination creates false incident facts, figures or deadlines | High | EFM product owner | Deterministic metrics, evidence-only drafting, citations, validation, abstention and human review |
| R-04 | Incorrect historical comparison due to date/filter/denominator errors | High | EFM business analyst + DBA | Approved metric definitions, parameterized query library, synthetic reconciliation suite, versioned definitions |
| R-05 | Prompt injection in user input or retrieved document | High | AI engineering + Information Security | Treat all content as untrusted, isolate instructions, ACL outside model, tool allowlist, adversarial testing |
| R-06 | Retrieval index leaks content after source permission change/deletion | High | Data owner + AI engineering | ACL metadata, revocation propagation, index/cache invalidation, periodic reconciliation and deletion tests |
| R-07 | Model/runtime outage or degraded response | Medium | Infrastructure + application owner | Health checks, capacity limits, monitoring, graceful disablement, existing manual workflow remains available |
| R-08 | Model consumes excessive CPU/RAM/GPU and impacts EFM-FIR | High | Infrastructure | Dedicated capacity assessment, quotas, queue limits, load tests, avoid unapproved shared host |
| R-09 | Model license/provenance is unsuitable or unclear | High | Procurement/legal + IT | Exact version/license review, provenance and hash verification, model inventory, approved artifact repository |
| R-10 | Dependency or model artifact vulnerability/supply-chain compromise | High | Information Security + IT operations | SBOM, vulnerability scanning, trusted sources, signed/hash verification, patching and rollback |
| R-11 | AI is mistaken for a fraud decision authority | High | EFM management | Scope boundaries, draft labels, training, no autonomous fraud confirmation or customer-impact decision |
| R-12 | Ticketing/department workflows assumed to exist when they do not | High | EFM business owner | Separate requirements/design workstream; do not claim ticket assistant is deployable until workflow exists |
| R-13 | Existing five roles insufficient for department-level access | High | EFM + IAM owner | Approve department membership, assignment scope and responder model; no ad hoc broad grants |
| R-14 | Audit trail lacks tamper-evident/append-only guarantees | High | IT security + DBA | Assess independent protected logging, database permissions, integrity monitoring and retention |
| R-15 | AI prompts/outputs/embeddings retained beyond approved period | High | Data governance + privacy | Define retention by artifact type, minimize storage, propagate deletion and backup expiry |
| R-16 | Unauthorized write/send/escalate/close action | Critical | EFM owner + application owner | No autonomous actions; explicit human confirmation; backend permission recheck and action audit |
| R-17 | External professional material is copied/indexed without rights | Medium | Legal/procurement + document owner | Review copyright/license and permitted internal use; store references/excerpts only as permitted |
| R-18 | Model change degrades quality or alters behavior | Medium | AI/model owner | Pin versions, regression suite, approval gates, model registry and rollback |
| R-19 | Incorrect or stale internal policy is presented as current | High | Document owner / Compliance | Source owner, version/effective date, superseded status, review cycle and citation validation |
| R-20 | Database workload from analytics degrades existing application | High | DBA + application owner | Read-only views, query limits, index review, replica consideration, load testing and monitoring |
| R-21 | Backups cannot restore model/index/configuration consistently | Medium | Infrastructure + AI operations | Versioned manifests, source-based index rebuild, restore drills and documented RPO/RTO |
| R-22 | User overreliance or insufficient training | Medium | EFM management | Training, limitations displayed, review evidence, feedback and periodic quality sampling |
| R-23 | Inference host or model endpoint exposed to broad network | Critical | Network security | Private interface, firewall allowlist, service identity, TLS, no browser-direct model access |
| R-24 | Pilot timeline/cost exceeds assumptions | Medium | Sponsor + project manager | Stage gates, time-boxed pilot, costed options, no procurement commitment before benchmark |

## Risk ownership and review

Named owners must be assigned by management. The listed roles are proposed accountable functions, not confirmed appointments. Review this register at design approval, before UAT, before production and after material model/data/permission changes.

## Escalation criteria

Immediately suspend the AI capability and invoke the bank incident process if there is evidence of unauthorized data disclosure, permission bypass, model artifact compromise, unapproved external transmission, unsafe autonomous action or inability to maintain required audit controls. Preserve necessary evidence using approved secure channels.
