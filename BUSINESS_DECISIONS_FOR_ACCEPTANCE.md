# EFM-FIR Business Decisions for Acceptance

**Purpose:** obtain explicit records-owner and EFM management decisions before changing sensitive search, relationship history, workflow authority, or historical import behavior. Recommendations below are proposals, not configured policy. No permissions or data rules change until approved.

## Decision 1 — Date meanings

**Question:** What dates should EFM-FIR retain for a historical incident?

**Recommendation:** distinguish (1) date occurred, (2) date detected, and (3) date registered in EFM-FIR. Continue using the existing detection field as-is; use the system creation timestamp for EFM-FIR registration. Add optional occurrence date only after records-owner approval, with explicit exact/approximate/unknown precision. Do not infer occurrence date from detection date or backfill existing records.

**Approval needed:** records owner confirms the definitions, approximate date representation, source for any legacy registration date, and allowed unknown-date handling. Schema proposal is in `DATE_MODEL_RECOMMENDATION.md`.

## Decision 2 — Protected victim-name search

**Question:** May roles with victim search find profiles by customer name, and under what matching behavior?

**Recommendation:** if approved, allow normalized exact name lookup using a keyed HMAC index and existing victim search permissions. Do not use unrestricted substring search or decrypt/scan all victim records per request. Keep results masked according to the existing role permissions and audit sensitive lookups.

**Approval needed:** permitted roles, exact versus prefix behavior, normalization/diacritics policy, audit/retention expectations, and whether the bank authorizes an index backfill. No name-search index or backfill is implemented.

## Decision 3 — Entity and indicator unlinking

**Question:** Who may correct an incorrect association, and how should its history be retained?

**Recommendation:** authorize only an explicitly designated existing role; require a reason; mark the association inactive rather than deleting it; retain creator/remover/time/reason; audit the action; exclude inactive links from current relationship summaries while allowing authorized history review. Never delete the underlying profile or incident.

**Approval needed:** role authority, mandatory reason, any second-person review for confirmed entity links, who can view removed-link history, and retention period. No entity/indicator unlink capability is implemented. Existing victim-link removal remains governed by its separate current permission/API.

## Decision 4 — Record ownership and reviewer authority

**Question:** Who may edit an incident at each status, and which roles may review, reject, close, reopen, or confirm/reverse classification?

**Recommendation:** define separate rules for draft ownership, post-submission corrections, review authority, and final approval. Keep existing backend permission checks in force; do not infer assignment or manager-only approval. Avoid introducing assignment queues unless the business identifies a real ownership need.

**Approval needed:** whether only the registering officer can edit a draft; who may edit submitted/closed records; whether supervisor/manager authority differs; allowed reasons and status transitions; whether final approval requires a second role. No permission grants are proposed in this document.

## Decision 5 — Legacy import rules

**Question:** How should incomplete or inconsistent historical workbook rows be treated?

**Recommendation:** preserve source incident IDs and original values; preview row-level errors; import valid rows transactionally only after a user confirms; never fabricate severity, status, currency, branch, or occurrence dates. Use authenticated importer attribution while retaining source registrar text as historical source data. Detect duplicate IDs without overwriting existing incidents.

**Approval needed:** authoritative workbook/version and column mapping, accepted date formats, currency codes/precision, missing mandatory-field handling, status/severity mapping, duplicate policy, correction workflow, and retained source workbook requirements. Test only with a sanitized workbook in an isolated database.

## Decision 6 — Roles, maker-checker, and sensitive access

**Question:** Which EFM job functions may register, edit, review, approve, close/reopen, confirm fraud classification, access sensitive profile data, export records, administer users/references, and inspect audit history? Are multiple role assignments permitted, and is an independent Auditor/Compliance account required?

**Recommendation:** retain the five current role concepts provisionally; separate registrar, reviewer, manager, technical administrator, and read-only duties; require a different named actor for review of the registrar's incident; prevent incompatible multi-role combinations; add Auditor/Compliance only if Internal Audit/Compliance approves an application access need. Keep Administrator oversight redacted and separate from sensitive profile access. See `ROLE_ACCESS_CONTROL_ASSESSMENT.md` and `ROLE_ACCESS_CONTROL_DESIGN.md`.

**Approval needed:** approve role audience/mapping, action authority by status, self-review prohibition, final approval and confirmation rules, record/branch scope, PII reveal/search and export scope, auditor access, multiple-role/temporary coverage policy, privileged role approval, and recertification. No role grants or user assignments changed during the assessment.

## Approval record

Record decision owner, approver, date, approved option, conditions, and related change reference for each item. Until recorded, retain current behavior and mark dependent implementation/UAT as pending.

## Decision 7 — Victim personal-information access and scope

**Question:** Which named job functions may view a victim's full name, customer/account reference, telephone, email, address, contact reference and notes? Is access division-wide, linked-incident/creator/assignee scoped, branch scoped, or a combination?

**Verified current behavior:** System Administrator and Read-Only have no victim permissions. Manager has masked `victim.view` and `victim.review`; Officer has `victim.search` and `victim.create`, with response fields masked; Supervisor has full `victim.sensitive.view` plus view/search/create/edit/review. Victim endpoints do not currently enforce creator, assigned incident, or branch scope. The profile endpoint accepts either `victim.view` or `victim.search`, so an Officer with a known ID may read a masked profile and its linked incident summaries. Existing UI masking reflects these backend results.

**Recommendation:** keep Administrator denied; keep Manager masked by default; permit Officer reveal only if management approves a narrowly scoped operational need (such as a victim created by them or associated with an incident they may access); scope Supervisor reveal to an approved supervisory remit; keep Read-Only denied unless its audience and masked use are defined. Add an Auditor/Compliance role only with Internal Audit approval, read-only scope, and masked-by-default fields. Retain encryption and HMAC exact lookup. Require purpose/reason, record-level access auditing, and periodic review for any exceptional reveal.

**Approval needed:** role-specific field list and audience; officer/supervisor resource scope; user-to-branch/team mapping; manager escalation authority and approval; read-only audience; Auditor access; exact-search and incident-detail audit policy; retention/monitoring owner; treatment of users with multiple roles. No sensitive-view grants or new roles were added. The code change adds per-record audit events only.
## Increment 15 — decisions still open

- Confirm whether the existing `coordination.request.assign` authority is the approved authority for routing outside a configured or conflicting Fraud Type mapping. This implementation does not add permission grants.
- Confirm the minimum incident context Department Users may see. Current access is request-assignment and active-membership scoped; no visibility to all incidents for a Fraud Type is granted.
- Define any SLA calendar, due-soon threshold, reminder, or escalation policy before automation. Current overdue state uses only the recorded due date; there is no automatic escalation.
- Approve scanner operations and any database-enforced audit-integrity control before production. Source-level append-oriented events are not represented as tamper-proof audit storage.

No approval is recorded by this implementation. See `INCREMENT_15_IMPLEMENTATION_STATUS.md`.
