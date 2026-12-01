# EFM-FIR Recommended Role and Permission Design

**Status:** proposed target; requires EFM management, IAM, Information Security, Records Management and (for audit access) Internal Audit approval. Not active configuration.

## Victim-information access target (proposal; not active)

The current permissions explain why Manager and Officer screens mask the customer's name, account reference and telephone: neither role has `victim.sensitive.view`. Only Supervisor currently has that permission. Do not change grants until the approval record in `BUSINESS_DECISIONS_FOR_ACCEPTANCE.md` is completed.

| Role | Proposed default victim access | Scope/control proposal |
|---|---|---|
| System Administrator | No victim directory or PII | Retain technical/user/reference duties; no implicit sensitive-data override |
| EFM Officer | Create and exact HMAC search; masked by default | Consider full details only for a victim the officer created or linked to an incident the officer registered/is assigned to, with current authorization and audited purpose. No division-wide reveal |
| EFM Supervisor | Operational profile read/review; sensitive reveal only as required | Scope to approved supervisory responsibility (assigned incidents/team/branch); audit each revealed profile; prohibit reviewing own sensitive changes where policy requires independent review |
| EFM Manager | Masked management view by default | Full details only for approved escalation/exception, with purpose, reason, time limit and audit; whether manager can grant/approve this access is unresolved |
| Read-Only EFM User | No access today; if approved, masked read-only summaries | Identify the audience and business need before granting even masked profile access; no search, mutation, export, or reveal by default |
| Independent Auditor/Compliance (optional) | No current account/role; if approved, read-only masked evidence | Internal Audit defines case scope; no operational edit/review; sensitive fields only if specifically approved and independently audited |

Use a centralized backend policy: explicit action permission **and** resource scope **and** field-level permission. A role grant alone must not authorize all victim records. Candidate scope attributes are creator, linked incident registrar/assignee and branch, but user branch membership is not modeled. Exact protected search must remain HMAC-backed and should return only records the caller may access; a known UUID must not bypass scope. Do not add arbitrary emergency reveal until approval defines approver, reason, duration, alerting and after-the-fact review. Do not use browser-only masking.

The current backend change adds per-victim audit references when sensitive search/list results or incident-associated victim details are revealed. This is an accountability improvement, not a scope control or tamper-proof audit guarantee. It stores no raw search value or decrypted field in audit payloads.

### Decisions required before a victim-policy implementation

1. Should Officers see full PII for their own created victim profile, for victims linked to their incidents, for assigned incidents, or only after Supervisor authorization?
2. What defines Supervisor scope: branch, team, assigned incident, division-wide operational responsibility, or a combination? Who assigns users to branches/teams?
3. Does Manager need full PII for escalations? If yes, who authorizes it, what reason/duration is required, and who reviews access?
4. Should Read-Only users see masked victim profiles at all, and who is that role for?
5. Should sensitive name search be supported? Current search is exact identifier-only; no name search exists.
6. Does Internal Audit require direct application access, and may it ever see unmasked fields?
7. Which reads must be audited: exact search attempts, result rows, profile views, incident-detail associations, list views, exports, and denied requests? Define retention/monitoring owner.
8. Are multiple-role combinations allowed, and can any combination bypass the above scopes?

## Design objectives

- Roles describe job duties; permissions authorize specific actions; backend policy decides every request.
- Default deny. Separate module access, record access, sensitive-field reveal, mutation, review, export and administration.
- Prevent self-review and incompatible duties by user identity, not merely by role label.
- Keep System Administrator out of business decisions and sensitive victim/entity/indicator access.
- Keep Clari5 independent. EFM-FIR roles govern manual registration, historical records, authorized review and reporting only.
- Use the smallest role set that supports actual staffing. Avoid creating a role for every task.

## Recommended role catalogue

The first five are the existing roles and should remain the migration baseline. “Independent Auditor/Compliance Reviewer” is a proposed optional sixth role, not currently present in source.

| Target role | Why it exists | Core duties | Explicit exclusions |
|---|---|---|---|
| System Administrator | Keep accounts, approved references and application access operational | Create/disable accounts; apply approved fixed role profiles; manage permitted reference values; redacted oversight only | No incident create/edit/review/confirm; no PII/indicator reveal; no export; no audit alteration |
| EFM Officer / Incident Registrar | Capture manual reports and maintain source facts | Create draft, complete permitted draft, submit own record; search and explicitly link approved historical profiles/indicators | No review/approval/confirmation of own or other records; no broad post-submit editing absent approved correction authority |
| EFM Supervisor / Reviewer | Independent operational quality control and authorized workflow progression | Review another user's submitted record; request/correct via approved path; use sensitive data only when required; record reasons | No review of own incident; no reference/user administration; no unrestricted export |
| EFM Manager | Division oversight and accountability | Review aggregates, workload/status and currency-separated exposure; approve only decisions management explicitly assigns | Do not use Manager as a workaround for missing operational permissions; no general user administration; no sensitive reveal by default |
| EFM Read-Only Viewer | Let designated non-operators understand approved institutional history | View masked/approved incident summaries and reports | No create/edit/review, sensitive reveal, profile write, or export by default |
| Independent Auditor / Compliance Reviewer (conditional) | Preserve assurance independence where Internal Audit/Compliance needs direct evidence | Read audit events and, if approved, redacted incident samples; export only under separately approved purpose | No operational write, user/reference admin, review/approval, sensitive PII or full indicator reveal by default |

### Role questions answered

- **Keep Supervisor and Manager separate:** yes, because operational quality control and management accountability are different duties. The current shared review permission must be split or constrained after transition decisions; the titles alone do not create separation.
- **No separate Analyst role yet:** current APIs do not establish a distinct analyst workflow or authority. A future analyst template is justified only if the organization identifies a separate team needing different sensitive access or review responsibility.
- **Auditor is conditional but recommended when needed:** Internal Audit should not borrow System Administrator or Manager credentials. The role may be unnecessary as an application account if approved assurance is performed through bank-controlled audit exports/log access, but this is a governance decision.
- **Read-only has a valid use:** keep it for approved non-operators. Name the audience and choose full versus redacted incident access before assigning it.

## Proposed permission architecture

Use a stable catalog of action permissions and a centralized policy layer. Permission codes should answer *what* the caller may do; contextual policy should answer *which record/fields* are available.

### Permission layers

1. **Authentication/account state:** active named user, valid token, no revocation; future SSO/MFA per bank IAM.
2. **Module/action authorization:** explicit permission such as `incident.view`, `incident.create`, `incident.edit`, `incident.review`, `export.records`.
3. **Resource authorization:** record status, registered-by user, assigned officer, branch or team, and reviewer separation. Apply in service/policy functions shared by every API route.
4. **Field authorization:** full versus masked payload for victim/customer, entity, indicator, narrative and financial values. Never rely on React hiding.
5. **Purpose/assurance controls:** reason for high-risk reveal, confirmation, export or emergency access; write an audit event with no plaintext secret.

### Proposed action permissions (design vocabulary, not currently implemented)

Do not add all codes automatically. Approve the matrix first and keep bundled current permissions compatible during migration.

| Permission concept | Purpose / distinction |
|---|---|
| `incident.view` / `incident.oversight.view` | Operational detail versus limited redacted summary, retained as separate paths |
| `incident.create` | Create a draft/manual registration; imports should be a separately approved capability if duties differ |
| `incident.edit.own_draft` | Modify only own draft; avoids current global edit behavior |
| `incident.correct.submitted` | Optional, controlled correction after submission with reason/history; approval required |
| `incident.review` | Review and return/reject another user's submission, as policy allows |
| `incident.transition.<approved action>` or equivalent centralized transition policy | Distinguish review, approval, closure/reopen authority without exposing arbitrary status changes |
| `incident.confirm` | Confirm/reverse classification with separate reviewer identity and reason |
| `incident.assign` | Assign/transfer work only if management approves assignment operations |
| `victim.view`, `victim.search`, `victim.sensitive.view`, `victim.create`, `victim.edit`, `victim.review` | Preserve separate browse, exact lookup, reveal and mutation semantics |
| `entity.view`, `entity.search.sensitive`, `entity.sensitive.view`, `entity.create`, `entity.edit`, `entity.review` | Evaluate separating sensitive exact search from full-field reveal |
| `indicator.search`, `indicator.create`, `indicator.reveal` | Keep exact type-scoped lookup distinct from full value reveal |
| `report.view`, scoped `export.*` | Separate report viewing and each export class; prevent broad export implication |
| `audit.view`, optionally `audit.detail.view` | Read audit index vs approved change details; audit detail must be redacted and approved |
| `user.manage`, optionally `role.assign` | Separate user lifecycle from assigning privileged roles if needed; dual approval for privileged assignment is recommended |
| `reference.manage` | Manage only approved reference classes; use independent approval/versioning for codes/status/severity where policy requires |

The concepts above are a design proposal only. Existing exact permission codes are documented in the assessment. There is currently no application-level arbitrary permission grant per user; users inherit the union of role grants.

## Proposed module-level target matrix

Legend: **R** = masked/approved read; **S** = sensitive read by need; **C** = create; **E** = edit within approved scope; **V** = review; **A** = administration; **X** = export; **O** = redacted oversight; **—** = no default access. A check mark in this proposal is not a current grant.

| Module/action | System Admin | Officer | Supervisor | Manager | Read-Only | Auditor (conditional) |
|---|---:|---:|---:|---:|---:|---:|
| Dashboard | O | R | R | R | R/O per audience decision | O only if approved |
| Incident list/detail | O | R | R | R | R/O per audience decision | O/sample only if approved |
| Register/save own draft | — | C | Optional backup C only if approved | — | — | — |
| Edit own draft | — | E-own | E-own/authorized correction | — | — | — |
| Correct submitted record | — | — | E with reason/approved status | Only if assigned by policy | — | — |
| Submit own draft | — | C-own | C-own only if separately approved | — | — | — |
| Review another user's incident | — | — | V | Only defined escalation/final approval | — | — |
| Approve/close/reopen | — | — | Only specific approved transitions | Specific management transitions if approved | — | — |
| Confirm/reverse fraud classification | — | — | V, distinct from maker | Second/final authority only if approved | — | — |
| Victim masked read | — | Need-based | Need-based | Aggregated/approved | — | — |
| Victim exact search / sensitive reveal | — | Limited exact/search need | S when required | — by default | — | — |
| Victim create/edit/link | — | C/link if assigned need | E/reviewed correction | — | — | — |
| People & Organizations masked read | — | R | R | R | R | — |
| Entity sensitive read/search | — | Need-based S | S when required | — by default | — | — |
| Entity create/edit/link | — | C/link | E/review | — | — | — |
| Indicator exact search | — | Need-based | Need-based | R/masked | — | — |
| Indicator create/reveal | — | C; reveal only by approved need | C; S reveal by need | — | — | — |
| Reports | — | — | R | R | R | Approved audit/summary only |
| Export | — | — | Narrow operational exports only if approved | Approved management extracts | — | Separate approved audit extract only |
| Reference maintenance | A, approved scope | — | — | — | — | — |
| User/role administration | A, privileged assignment controlled | — | — | — | — | — |
| Audit history | Current limited audit list only if retained | — | Own action confirmation only if policy | Oversight summary only if approved | — | R, independent and read-only |

### Sensitive-field rules

- Mask victim/customer identifiers and account references on search results and list views; reveal only with an explicit business need and approved permission.
- Keep indicator lookups exact, typed and HMAC-backed. Never grant a browse-all endpoint or place plaintext values in logs/audit/export by default.
- Treat incident narratives and free text as potentially sensitive. Current oversight detail includes a brief description, so review whether that field should be omitted or separately classified.
- Manager dashboard aggregates may be approved without providing row-level customer or investigation data. Financial amounts remain currency-separated.
- Evidence files are not currently exposed through an evidence API; no role should be described as having evidence access until protected storage and download checks exist.
- Audit has no app update/delete endpoint, but database append-only integrity is not enforced. Give auditors read-only access at the application level and protect audit storage with separate DB privileges, retention, monitoring and/or tamper-evident controls.

## Segregation and multi-role policy

### Incompatible duties (target)

- Incident maker and reviewer for the same incident.
- Incident reviewer and final approver for the same action when policy requires two-person approval.
- Incident operator and independent auditor.
- System administrator and business reviewer/decision maker.
- User/role administrator and self-approved privileged role assignment.
- Reference code/status/severity maintainer and sole approver of their own classification change, if a second approver is mandated.

### Multiple-role policy recommendation

Default to **one primary role per user**. Do not expose unrestricted multi-select role combinations in ordinary administration. If a user needs temporary coverage, use an approved time-bounded assignment record or controlled exception process with approver, justification, start/end date, scope, and automatic expiry. That mechanism does not exist and would require design and likely schema work.

At minimum, block Administrator+business-role, Auditor+operational role, and maker+reviewer combinations. Independently enforce `actor_id != incident.registered_by_id` on review/approval actions even if role assignment prevents the most common conflict. Exclude the actor's own incidents from assigned review queues. These safeguards require approved business policy and tests.

If staffing makes dual responsibility unavoidable, use a named second person for the conflicting action, manager-approved short exception, complete audit trail and retrospective recertification. An individual holding both Supervisor and Manager is not independent of themselves.

### Emergency privileged access

Break-glass should be a separate, controlled procedure, not a permanent extra role: named privileged account, strong MFA, specific approved incident, short duration, alerting, reason captured before access, no shared credentials, and next-business-day independent review. The current app has no break-glass workflow or MFA step-up; satisfy it through an approved IAM/operations control until implemented.

## User and role administration target controls

- Assign role templates from an approved job/position mapping; keep permissions fixed and version-controlled unless the bank approves governed delegation.
- Require a second approver (not the target user) for System Administrator, reviewer, sensitive reveal, export, and Auditor assignments. If the application cannot support this, require a controlled external approval and evidence record before the administrator changes access.
- Reassignment must atomically replace the primary role, record before/after, actor, approver, reason and effective time, and take effect on the next request. Keep inactive accounts disabled immediately.
- Transfer/departure: disable first, revoke sessions/tokens, transfer assigned work through an approved process, retain historical actor attribution, never delete historic users/audit events.
- Recertify privileged and sensitive access at a bank-approved interval and after transfers. Export an access report with role, permissions, manager, last login and approval reference; current UI has user filters but no recertification workflow.
- Admin reset currently changes password hash but does not visibly revoke all existing tokens for that user. Add session/version revocation or document an approved compensating control before live use.
- Track role-template version. `sync_rbac()` rewrites grants for known roles from source templates; document and approve every template change and verify the effect on all users before running seed/synchronization.

## Migration and compatibility strategy

No role migration is authorized or required for this assessment. Preserve existing role names, IDs, user-role rows and audit history until the new design is approved.

If approved later:

1. Inventory current role counts and user combinations in a read-only, authorized environment; produce a per-user before/after mapping and identify zero/multiple-role exceptions. This assessment did not query the database.
2. Approve target names, role grants, status actions, scopes, auditor eligibility and exception policy. Confirm any values with HR/IAM and Internal Audit.
3. Build a forward-only migration only if schema changes are necessary (e.g. role-template version, effective dates, approval records, assignment scope); never edit applied migrations. If only role rows/grants change, use a reviewed data migration or controlled administrative command with backup and dry-run report.
4. Add new role records first; map users explicitly; never map a user to a more privileged role by default. Preserve old role IDs/labels in audit evidence and retain historical actor references.
5. Deploy backend support for old and new role names only for a bounded transition window. Verify least privilege and new denied cases before changing assignments; remove old aliases only after all users are mapped and UAT signs off.
6. Run migration/grant reconciliation on a verified isolated PostgreSQL clone, then a read-only production preflight and authorized change window. No downgrade that discards assignments; prepare a reviewed forward rollback plan and backup restore strategy.
7. Immediately verify each role's `/auth/me`, API allow/deny matrix, profile masking, export denial and self-review prevention. Record before/after assignment counts and audit events.

Because role permissions are resolved from database join rows on every request, successful role changes affect the next request without JWT reissue. That is useful for revocation, but session revocation after password reset and audit of administrative role change still require explicit verification.

## Test design required before implementation approval

Use synthetic fixtures on a verified isolated PostgreSQL test database only. Extend current `test_rbac.py`, `test_users.py`, and `test_incidents.py` to prove:

- Anonymous and underprivileged direct API calls receive 401/403 even if the UI is bypassed.
- Officer creates/submits own record; cannot review or change status; cannot edit another user's record unless approved correction scope permits it.
- Supervisor reviews another officer's submitted record; is denied when reviewing own record; cannot assign itself Manager/Admin or export unless approved.
- Manager sees approved management data, cannot use restricted mutation/sensitive endpoints, and only gets final approval if approved.
- Read-only viewer cannot mutate, search sensitive data, or export.
- Administrator retains approved redacted dashboard/incident oversight and user/reference administration but cannot create/edit/review/export or view restricted profiles/indicators.
- Auditor (if added) can read approved audit scope but cannot edit users, references, incidents, profiles, or audit events.
- Multiple-role incompatible combinations are rejected at API and UI; role changes take effect immediately; inactive users lose access.
- Account assignment scope and branch restrictions are enforced on object IDs, query lists, dashboards, related records, and exports if adopted.
- Audit create/update events contain actor, target, reason and role change, but no passwords, token, raw personal identifiers or plaintext indicator values.
- No application endpoint can update/delete audit history; production DB role cannot modify audit table except through the approved append path (operational test).

## Increment 15 source status clarification

Fraud Type ownership is now used as request-routing guidance, not as a prerequisite for request creation. Where no effective mapping exists, an EFM request creator may choose an active department. Routes outside configured or conflicting ownership require the existing request-assignment permission and a reason. Department access is still limited to requests actually assigned to an active department where the user has current membership. This is source behavior, not approval to expand department-wide incident visibility. See `INCREMENT_15_IMPLEMENTATION_STATUS.md`.
