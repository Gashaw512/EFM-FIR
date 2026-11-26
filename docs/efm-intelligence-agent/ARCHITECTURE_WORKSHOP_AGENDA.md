# Architecture and Business Decision Workshop Agenda

**Purpose:** resolve the decisions needed before any implementation commitment.  
**Suggested duration:** 1 day (6 hours of working sessions plus breaks)  
**Status:** proposed agenda; attendees and decisions are not yet confirmed.

## Required participants

- EFM business owner and representatives who register, review and manage incidents.
- CIO/IT application and enterprise architecture representatives.
- Information Security, IAM, infrastructure/network and database representatives.
- Incident data/records owner and reporting/finance data owner.
- Owners of policies/procedures proposed for knowledge retrieval.
- Legal, Privacy, Compliance and Procurement as the bank determines necessary.
- UAT/test lead and records/audit representative.

## Pre-read

1. `PHASE_2_ARCHITECTURE_VALIDATION.md`
2. `MANAGEMENT_DECISION_PAPER.md`
3. `BUSINESS_REQUIREMENTS.md`
4. `ROLE_AUTHORIZATION_APPROVAL_MATRIX.md`
5. `AI_DATA_CLASSIFICATION_MATRIX.md`
6. `PILOT_SCOPE_AND_ACCEPTANCE_CRITERIA.md`
7. `MANAGEMENT_RISK_AND_DECISION_REGISTER.md`
8. Current EFM-FIR role definitions, incident lifecycle, data dictionary and deployment/security policies, supplied by the accountable owners.

## Agenda

| Time | Topic | Required output |
|---|---|---|
| 09:00–09:20 | Welcome, authority, scope and non-goals | Named decision owner; confirm no production-data or Clari5 scope |
| 09:20–09:50 | Current EFM-FIR capabilities and verified gaps | Accept/correct source-backed baseline; identify deployed-system facts needing separate validation |
| 09:50–10:25 | EFM-FIR vs Clari5 boundary and three-capability model | Approve or revise capability boundaries and dependencies |
| 10:25–10:40 | Break |  |
| 10:40–11:20 | Incident confirmation, data definitions and historical imports | Approved definition, decision authority, correction and legacy-data treatment or named follow-up |
| 11:20–12:05 | Five-role access matrix and sensitive data | Role-to-capability decision; field-level restrictions; denied access; self-review rules |
| 12:05–12:45 | Departmental coordination workflow | Department source, requester/coordinator/responder/reviewer/closer responsibilities, state diagram and incident closure boundary |
| 12:45–13:30 | Lunch |  |
| 13:30–14:00 | Due dates, reminders, escalation and evidence | SLA/calendar policy, recipients/channels, response evidence, retention and exceptions |
| 14:00–14:35 | AI/data classification, document governance and audit | Allowed fields and documents, ACL owner, prompt/log retention, audit protection |
| 14:35–14:50 | Break |  |
| 14:50–15:20 | Local model/runtime and public repository security workstream | Approve evaluation criteria/owners; decide repository visibility review; no model procurement decision unless authorized |
| 15:20–15:50 | Synthetic pilot KPIs, scenarios and stop gates | Baseline plan, target approval, test dataset owner, go/no-go criteria |
| 15:50–16:00 | Decision readback, unresolved items and owners | Decision register updated with owner and due date |

## Decision rules for the facilitator

- Label each item **approved**, **rejected**, **revised**, or **unresolved**. Record dissent and rationale.
- Do not convert an unresolved topic into an implied default.
- A decision on synthetic pilot scope does not authorize production data, application permissions, database changes, deployment or model procurement.
- Do not conflate a model draft with an EFM decision, incident confirmation, task assignment or closure.
- Escalate policy matters to the authorized bank owner; engineering cannot decide them by implementation convenience.

## Workshop exit checklist

- [ ] Existing vs proposed capabilities accepted or corrected.
- [ ] Business owner and technical/security owners named.
- [ ] Confirmed-fraud and historical-import definitions decided or assigned.
- [ ] AI role/object/field access decision recorded.
- [ ] Department membership source and scope decided or assigned.
- [ ] Coordination lifecycle, review, closure, due-date and escalation rules decided or assigned.
- [ ] Classification, approved documents, retention and audit decisions recorded.
- [ ] Synthetic pilot scope/KPIs and go/no-go criteria approved or revised.
- [ ] Public repository visibility/security review owner assigned.
- [ ] No undocumented production or deployment authorization inferred.
