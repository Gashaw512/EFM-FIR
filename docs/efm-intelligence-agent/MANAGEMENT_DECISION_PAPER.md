# Management Decision Paper — EFM Intelligence and Coordination Proposal

**For:** EFM Management, CIO/IT Management, Information Security and relevant data owners  
**Status:** Decision requested; no stakeholder approval is recorded by this paper  
**Decision stage:** Architecture and synthetic feasibility planning only  
**Date:** 26 November 2026

## Decision sought

Approve or decline the next planning stage for three independent but integrated capabilities: (1) a read-only, source-cited EFM Intelligence Agent, (2) a separately governed Departmental Coordination Engine, and (3) Historical Fraud Intelligence based on deterministic, explainable information. Approval at this stage should be limited to requirements workshops and a synthetic-data feasibility pilot. It must not authorize production data access, permission changes, database migration, model procurement, live departmental assignments, deployment, or changes to Clari5.

## Executive recommendation

Proceed to decision workshops and a time-boxed synthetic pilot only after accountable owners approve scope, test environment, success measures, and security controls. Do not implement the coordination workflow until EFM has approved its operating rules and department access model. Keep AI advisory and read-only: the model may summarize and draft, but it must not decide or mutate business records.

## Current position

**SOURCE VERIFIED:** EFM-FIR uses React, FastAPI, PostgreSQL and existing JWT/RBAC. Five roles are present. Incident review/confirmation controls, investigation notes, evidence metadata and incident/profile links exist. The source has an `is_confirmed_fraud` field, but its business meaning, authority and legacy-data treatment require approval. The source does not provide department membership authorization or a full assignment, response, clarification, due-date, escalation and ticket-closure lifecycle. No AI runtime or retrieval system is implemented.

**EXTERNAL VISIBILITY CHECK:** the GitHub repository is labeled Public. The bank must confirm whether this is authorized and direct an approved history/artifact exposure review. This paper does not assert a secret leak and did not inspect secrets.

## Proposed business outcomes and measurable benefits

Potential benefits are hypotheses, not guaranteed savings or loss reduction. Establish a baseline before the pilot and compare it with the same synthetic scenarios afterward.

| Outcome to test | Measure | Pilot evidence |
|---|---|---|
| Faster historical retrieval | Median and p95 time to locate cited records for a fixed question set | Timed baseline vs assisted run, same users/scenarios |
| More reliable answers | Correct answer and citation coverage on a business-authored gold set | EFM-reviewed expected sources and results |
| Less manual report preparation | Median time to produce a selected report draft from approved synthetic records | Manual vs assistant-aided time; human correction time included |
| Safer retrieval | Unauthorized record/document disclosures | Zero successful unauthorized retrievals in the defined role/object test suite |
| Clearer task workflow | Completion of tabletop assignment/response/clarification scenarios without lost ownership/history | Scenario checklist, issue log and EFM sign-off |
| Usable local operation | p50/p95 latency, queue wait, resource consumption and service availability in test window | Runtime benchmark on approved non-production compute |

Do not claim fraud-loss reduction, productivity savings, turnaround improvement or department performance until a representative baseline and sufficient real operating data are approved and collected.

## Relationship to existing systems

- **EFM-FIR** remains the internal incident registry and historical record system.
- **Clari5** remains the bank's existing detection/alert-management platform. No Clari5 integration or replacement is proposed in the pilot.
- **Coordination Engine** would create requests linked to an existing incident; it must not duplicate the incident or merge a ticket status into incident status.
- **AI Agent** reads only the authorized source subset and creates advisory drafts; it is not a decision engine or workflow actor.

## Scope options

| Option | Description | Assessment |
|---|---|---|
| A. Defer | Continue current EFM-FIR only. | No new risk or cost; leaves retrieval/reporting and coordination hypotheses untested. |
| B. Recommended: decide and synthetic pilot | Workshops plus isolated synthetic tests for a read-only assistant and ticket-process tabletop; no source changes to production app. | Creates evidence at low data risk; requires staff time and isolated compute. |
| C. Implement coordination first | After policy approval, build deterministic task workflow independently of AI. | Addresses operational accountability directly; requires department IAM, workflow decisions and schema/API work. |
| D. Combined production program now | Implement AI, ticketing and historical analytics together. | Not recommended before ownership, permissions, data definitions, host, license and test evidence are approved. |

## Requested approvals

Management is asked to record a decision for each item in `MANAGEMENT_RISK_AND_DECISION_REGISTER.md`:

1. Whether to proceed with Option B and appoint named EFM, IT, IAM, data/document, Information Security and test owners.
2. Confirm the AI pilot uses synthetic data only and one synthetic approved-style policy document.
3. Approve the workshop to define confirmed-fraud semantics, including imports and corrections.
4. Direct a separate coordination process design covering departments, assignment, response, review, due dates, reminders, escalation and closure.
5. Direct IT/Information Security to assess public repository visibility and source-history exposure.
6. Authorize evaluation—not procurement—of local model/runtime candidates on an isolated non-production host.

## Constraints and stop conditions

Stop or defer if synthetic data cannot be isolated, the test model can reach external services, authorization cannot be enforced before retrieval, audit evidence cannot be protected, no business owner can define “confirmed,” or critical/high security findings remain unresolved. Existing EFM-FIR must remain usable if AI is disabled or unavailable.

## Decision record (to be completed by management)

| Decision | Approve / decline / revise | Approver and role | Date | Conditions |
|---|---|---|---|---|
| Option B planning and synthetic pilot | Pending |  |  |  |
| Pilot data boundary and success measures | Pending |  |  |  |
| Coordination requirements workstream | Pending |  |  |  |
| Public repository security review | Pending |  |  |  |
| Model/runtime evaluation only | Pending |  |  |  |

No approval is inferred until this table or the bank's formal decision record is completed.
