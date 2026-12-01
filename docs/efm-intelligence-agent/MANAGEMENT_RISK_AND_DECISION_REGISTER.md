# Management Risk and Decision Register

**Status:** open register for decision workshop. No item is approved unless a named authority records it in the status/evidence columns.  
**Review cadence:** at each architecture gate and before pilot entry.

## 1. Risks

| ID | Risk | Likelihood / impact (initial qualitative) | Proposed control / response | Owner to assign | Status |
|---|---|---|---|---|---|
| R-01 | Repository is publicly viewable, contrary to bank expectations; source history may contain sensitive material. | Unknown / High | Confirm authorization immediately; approved history/artifact scanning; treat any confirmed exposure under incident response and credential lifecycle. | Management + IT Security | Open |
| R-02 | AI retrieval leaks records because permissions are checked after retrieval or only in UI. | Medium / Critical | Authorization before query/context; row/document/field ACL; citation recheck; direct API negative tests; fail closed. | IT + Information Security | Open |
| R-03 | Meaning of `is_confirmed_fraud` is misunderstood, especially for imported/legacy records. | High / High | Approve status/decision definition, authority, evidence, correction history and imported-record rule before pilot data design. | EFM / records owner | Open |
| R-04 | Prompt injection or hallucination leads users to rely on unsupported conclusions. | Medium / High | No tools/write authority, citations, abstention, draft label, adversarial tests and human review. | EFM + Information Security | Open |
| R-05 | Department users see unrelated incidents, victims or evidence. | High / Critical | Authoritative membership source, assignment scope, field-level access, reauthorization, revocation tests. | IAM + EFM + Information Security | Open |
| R-06 | Unapproved ticket statuses, SLAs or escalation rules change bank accountability. | High / High | Approve lifecycle/RACI/calendar/exception policy before implementation; start with no automatic escalation. | EFM management | Open |
| R-07 | Ticket completion is confused with confirmed fraud or incident closure. | Medium / High | Separate state machines and APIs; negative tests prove no implicit incident transition. | EFM + IT | Open |
| R-08 | Local model artifact/license/provenance or runtime security is unsuitable. | Medium / High | Legal/procurement review, hash/signature, SBOM, scanning, pinned versions and rollback. | IT + InfoSec + Legal | Open |
| R-09 | Existing UAT server lacks compute or AI service competes with EFM-FIR. | High / Medium | Do not assume current host suitability; benchmark isolated compute with resource ceilings. | Infrastructure | Open |
| R-10 | Prompt/response/embedding logs retain personal or confidential data too long. | Medium / High | Metadata-first logging; retention/legal basis; deletion propagation and access review. | Privacy/records + InfoSec | Open |
| R-11 | Weak/tamperable audit trail prevents accountability. | Medium / High | Assess protected forwarding/immutable retention; define fail behavior for actions. | IT Security / Audit owner | Open |
| R-12 | Metrics or patterns are misleading due inconsistent dates, status, currency, denominator or small samples. | Medium / High | Approved metric catalog, deterministic calculation, explicit denominator/as-of date/currency, small-sample policy. | EFM + Finance/data owner | Open |
| R-13 | AI outage or bad answer disrupts existing registry operations. | Low / High | Independent capability, kill switch, no AI dependency for normal workflow, tested fallback. | IT service owner | Open |
| R-14 | External document rights or outdated policies create legal/operational error. | Medium / High | Source-owner approval, license review, version/effective state and withdrawal propagation. | Document owner + Legal | Open |

## 2. Decision register

| ID | Decision required | Recommendation for discussion | Decision authority | Evidence / status |
|---|---|---|---|---|
| D-01 | Is public GitHub visibility authorized? | Confirm intended state; perform separate history and artifact security review before relying on public source. | Management / IT Security | Pending |
| D-02 | Proceed to synthetic feasibility pilot? | Approve bounded Option B only after test isolation and named owners. | EFM executive sponsor / CIO delegate | Pending |
| D-03 | Definition of confirmed fraud and authority to set/reverse | Publish approved data dictionary, decision maker, evidence and legacy/import rules. | EFM management / records owner | Pending |
| D-04 | AI permission mapping for five roles | Grant only narrow capabilities; decide row/field and management scope; no default admin bypass. | EFM management + InfoSec | Pending |
| D-05 | Sensitive data allowed in model/retrieval | Exclude victim/account/identifier/evidence from pilot and embeddings by default. | Data owner + Privacy/InfoSec | Pending |
| D-06 | Department directory and employee membership source | Use authoritative effective-dated IAM/HR/org source; do not create shadow user directory without rationale. | IAM / HR data owner / IT | Pending |
| D-07 | Ticket creator, requester, coordinator, assignee, reviewer, closer | Approve responsibility separation and conflicts; compare natural person across roles. | EFM management | Pending |
| D-08 | Primary department and multi-department assignments | Define whether one primary owner exists and who controls it. | EFM management | Pending |
| D-09 | Ticket lifecycle and status names | Approve state diagram separately from incident status/confirmation. | EFM management | Pending |
| D-10 | Due date, SLA calendar, reminders, escalation recipients/channel | Define calendars, pauses, grace periods, quiet hours, retries, delivery failures and audit. No automatic reassignment/closure. | EFM management + IT | Pending |
| D-11 | Ticket closure, cancellation, reopening and incident closure relation | Define authority, reasons and maker-checker; ticket completion must not close incident implicitly. | EFM management | Pending |
| D-12 | Evidence storage, sharing, malware scan and retention | Approve repository, classification, upload restrictions, access and deletion/legal hold. | IT + InfoSec + Records owner | Pending |
| D-13 | AI prompt/output and audit retention | Prefer metadata-only audit; decide whether/when content retention is necessary. | Records owner + Privacy/Legal + InfoSec | Pending |
| D-14 | Model family/runtime and acquisition route | Compare three candidates on synthetic benchmark; license/provenance check before selection. | IT architecture + Legal/Procurement + InfoSec | Pending |
| D-15 | AI hosting/network and service identity | Isolated non-production host, restricted private interface, no public egress or browser access. | Infrastructure + InfoSec | Pending |
| D-16 | Languages and acceptance thresholds | EFM-authored English/Amharic test corpus; approve thresholds and unsupported-language behavior. | EFM + IT | Pending |
| D-17 | Management KPIs and department performance | Approve definitions, periods, denominators, currency, exclusions, minimum sample and privacy. | EFM + Finance/data owner | Pending |
| D-18 | AI external integration/Clari5 boundary | No Clari5 integration in pilot; any later change requires separate business/security decision. | EFM + Clari5 service owner + IT | Pending |
| D-19 | Role concentration/emergency access | Approve privileged access, temporary delegation, expiry, alerting and retrospective review. | IT Security + EFM management | Pending |
| D-20 | Pilot exit and next funding gate | Require zero unauthorized disclosure, factual/source acceptance and resource evidence before next phase. | Management sponsor + InfoSec | Pending |

## 3. Decisions not delegated to implementation

Engineering may propose schemas, state validation, audit events and service boundaries. It must not choose the bank's definition of confirmed fraud, employment/department authority, response SLA, escalation recipient, incident closure rule, personal-data purpose, retention period, model license acceptance, or repository publication policy by default.

## 4. Decision log template

| ID | Outcome (approve / decline / revise / defer) | Rationale | Conditions | Owner | Approver / authority | Date | Review date |
|---|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |  |
