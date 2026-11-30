# EFM-FIR Role and Access Control Assessment

**Status:** original assessment below remains the policy baseline; this branch now contains a technical implementation of configurable roles and scoped Department User coordination described in the implementation delta at the end. It is not evidence of bank approval or a live account migration.
**Scope:** current checked-out application source and repository documentation. No database was queried, no live user/role assignments were inspected, and no permission implementation was changed. This is not a certification, penetration test, or approval for production use.

## Executive assessment

The five roles are real permission bundles, not merely labels. Backend endpoints enforce permission codes independently of frontend navigation, and `/auth/me` recomputes permissions from the user's current database role links on each request. A disabled user is rejected. Those are useful foundations.

Role composition remains a governance risk: `UserUpdate.roles` accepts multiple roles, the user interface permits selecting combinations, and permissions are combined additively. Increment 15 adds a service-level, immutable-user-ID denial for the registrant's review/approval-like status transitions and fraud confirmation/reversal, so role combinations cannot bypass that check. Other incompatible role combinations and final bank-approved review, closure, and confirmation authority remain unresolved; see `INCREMENT_15_IMPLEMENTATION_STATUS.md`.

Incident editing is also not scoped to the registered-by user, assigned officer, branch, or status. Any user with `incident.edit` can call the update API for any incident ID. The model has `assigned_officer_id`, but there is no assignment API/UI or assignment-scoped access rule. These are material record-level authorization gaps; changing role names alone will not fix them.

The recommended direction is to keep the five existing business/system roles as the starting point, make their responsibilities mutually intelligible, and stop relying on additive multi-role assignment for ordinary users. Add a distinct Auditor/Compliance role only if the bank needs named independent assurance access in this application. Do not create a separate EFM Analyst role unless management confirms a distinct job function and data-access need. Keep the System Administrator outside incident decision-making, and do not make its oversight permission a sensitive-information grant.

No role, permission, or database change is made by this assessment. A number of policy decisions remain with EFM management, HR/IAM, Information Security, Records Management, and Internal Audit.

## Evidence reviewed

### Current implementation inspected

- `backend/app/core/permissions.py`: complete permission catalog and five `ROLE_PERMISSIONS` grant lists.
- `backend/app/api/deps.py`, `backend/app/services/rbac.py`, `backend/app/api/auth.py`: authenticated request handling and permission resolution.
- `backend/app/api/users.py`, `backend/app/services/users.py`, `backend/app/schemas/user.py`, `frontend/src/pages/AdminUsers.tsx`: role assignment and account lifecycle.
- `backend/app/api/incidents.py`, `backend/app/services/incidents.py`, `backend/app/models/incident.py`: incident registration, edit, submit, status, confirmation, history, and oversight response paths.
- `backend/app/api/entities.py`, `victims.py`, `indicators.py`, their services and schemas: profile, search, sensitive-data and association permissions.
- `backend/app/api/dashboard.py`, `reports.py`, `audit.py`, `reference.py`, `health.py`: management data, exports, audit, reference maintenance and status routes.
- `frontend/src/App.tsx`, `frontend/src/components/navigation.ts`, `Layout.tsx`, `ProtectedRoute.tsx`, `frontend/src/lib/auth.tsx`: route and navigation visibility.
- `backend/tests/test_rbac.py`, `test_users.py`, `test_incidents.py` and related tests: current role/API assertions and lifecycle coverage.
- Models and migrations for roles, permissions, user-role links, incidents, status history, profiles and audit.

### Documentation reviewed

`README.md`, `TECHNICAL_AUDIT.md`, `DEVELOPMENT_ROADMAP.md`, `BUSINESS_DECISIONS_FOR_ACCEPTANCE.md`, `PHASE_3_DESIGN.md`, `PHASE_5_BUSINESS_REVIEW.md`, `DEPLOYMENT_READINESS.md`, `UAT_TEST_PLAN.md`, `IMPLEMENTATION_CHECKLIST.md`, and `PHASE_STATUS.md`.

The documentation itself marks workflow authority, record ownership, sensitive search, entity unlinking, legacy import rules, and production access decisions as unresolved. Older sections of `TECHNICAL_AUDIT.md` and deployment guidance describe earlier snapshots; current source was treated as authoritative where those documents conflict.

### Verification boundary

This assessment is based on checked-in source and tests, not a live database, deployed API, directory service, or named-role browser session. The tests demonstrate intended behavior when run, but their current execution status is recorded separately in `PHASE_STATUS.md`. No database migration, user inventory, privilege recertification, or production permission change was performed.

## Existing authorization design

### How it works

1. `permissions.py` defines permission codes and fixed role-to-permission templates.
2. `sync_rbac()` creates catalog rows and resets `role_permissions` links for each known role to match the code templates. It does not provide a managed, per-user permission exception model.
3. `get_auth_context()` validates the JWT, checks revocation and account activity, then resolves current permissions from database role links. Therefore role changes take effect on the next authenticated request without waiting for the JWT to expire; the token itself carries the user identity rather than a permission snapshot.
4. FastAPI route dependencies enforce exact permission codes or explicit “any permission” sets. This is authoritative for API calls.
5. React receives role and permission names from `/auth/me`; `Layout`, `ProtectedRoute`, and components hide links/actions. This is usability only and is not a substitute for backend enforcement.
6. The role assignment API accepts one or more role names. The UI presents independent checkboxes. Effective permissions are the union of every assigned role.

### Actual current permission catalog

| Permission | Meaning in source |
|---|---|
| `incident.view` | Full operational incident/dashboard view path |
| `incident.oversight.view` | Redacted incident/dashboard oversight path |
| `incident.create` | Create and submit an incident; also gates Excel import preview and commit |
| `incident.edit` | Edit incident fields; no owner/branch/assignment/status scope in the API service |
| `incident.review` | Change incident workflow status and confirm/reverse fraud classification |
| `user.manage` | Create, list, update, activate/deactivate users, reset passwords, assign roles |
| `reference.manage` | Manage existing reference endpoints; includes category/type/subtype/branch/channel maintenance |
| `report.view` | View report module and reporting APIs that require viewing |
| `export.records` | Export incident and historical CSV reports, subject to additional checks for history reports |
| `audit.view` | Read the audit list |
| `entity.view`, `entity.sensitive.view`, `entity.create`, `entity.edit`, `entity.review` | View profiles, reveal protected entity fields, create profiles/links, modify profiles/associations, review association status |
| `victim.view`, `victim.sensitive.view`, `victim.search`, `victim.create`, `victim.edit`, `victim.review` | Browse masked victims, reveal personal data, exact protected lookup, create/link, edit/unlink, review victim claim/notification state |
| `indicator.search`, `indicator.create`, `indicator.reveal` | Exact historical lookup, create/link, reveal full indicator value |

The names `incident.review` and `reference.manage` each bundle multiple actions. There is no separate permission for final approval, close/reopen, incident confirmation, import, user-role assignment, reference deactivation, or reading full audit-event payloads.

## Actual role-by-role assessment

### 1. System Administrator

- **Purpose / organizational responsibility:** technical account and approved reference administration, audit-list access, and explicitly limited incident oversight. In this application the role is not the EFM reviewer.
- **Business problem / appropriate activities:** user lifecycle support, role assignment from the existing fixed catalog, approved reference maintenance, service-level incident/dashboard visibility, and review of the available audit index.
- **Current grants:** `incident.oversight.view`, `user.manage`, `reference.manage`, `audit.view`.
- **Current module reach:** dashboard and incident registry/details through redacted oversight; reference data; user administration; audit list; system status. No reports/export, People & Organizations, Victim Registry, or indicator search by role grant.
- **Allowed now:** read oversight fields; maintain users and role assignments; maintain approved reference values; view audit list.
- **Not allowed by current role template:** create/edit/review/confirm incidents; export; view sensitive entity/victim identifiers; search/reveal indicators. This restriction is correct in principle.
- **Data limits:** oversight incident detail omits detailed narrative/control gap, external Clari5 reference, transaction reference, investigation status, and linked victim/entity/indicator sections. It includes common incident list fields, including brief description, type, severity, status, branch, registrar and financial figures. A brief description may still contain personal or investigative details; field-level content policy is not enforced at entry.
- **Risks / overlap:** `user.manage` plus `reference.manage` plus `audit.view` combines powerful access administration, classification administration and audit visibility. User administration allows an administrator to add another role to their own account while retaining System Administrator; additive grants can then yield operational review/sensitive permissions. There is no second-person approval for role grants.
- **If removed / can another role absorb it?:** removing the only operational access-administration role would prevent ordinary user/reference maintenance. EFM Manager should not inherit technical account administration; that would mix business outcomes with access control. A second administrator is required for continuity, but the role should not be used for business review.
- **Scenario / disposition:** needed when an account is locked, a staff member is transferred, or an approved fraud type/branch reference must be maintained. **Essential; retain but tighten role assignment and separate audit assurance.**

### 2. EFM Manager

- **Purpose / organizational responsibility:** management oversight and reporting across EFM's incident registry.
- **Business problem / appropriate activities:** monitor volumes and financial exposure, review submitted records, use authorized reports, and provide some recorded classification/association review under current grants.
- **Current grants:** `incident.view`, `incident.review`, `report.view`, `export.records`, `entity.view`, `entity.review`, `victim.view`, `victim.review`, `indicator.search`.
- **Current module reach:** full incident/dashboard access; workflow status and incident fraud-confirmation changes; reports and CSV export; masked entity and victim profiles; entity/victim review; masked exact indicator search. No direct sensitive-field reveal, incident creation/edit, entity/victim create/edit, indicator creation/reveal, user/reference administration, or audit-list access.
- **Allowed now:** incident review/status changes and confirmation/reversal; dashboard/reports/export; association review where data is masked; authorized historical lookup.
- **Not allowed now:** incident field editing or registration; direct victim/entity PII reveal; user/reference administration.
- **Risks / overlap:** manager shares the broad `incident.review` permission with supervisors, including status moves to rejected/closed/reopened and fraud confirmation/reversal. There is no manager-only final approval permission. Manager can export the incident register and eligible history summaries; exports are audited and history export additionally checks module-view permissions, but export policy and report content still need business approval.
- **If removed / can another role absorb it?:** Supervisor could view operational data, but combining it with management reporting and export increases operational privilege and reduces independent oversight. A read-only management user is not a substitute for an accountable EFM manager.
- **Scenario / disposition:** monthly management reviews, financial-loss oversight, or an authorized status decision. **Essential; retain, but distinguish management oversight from routine review and define manager-only authority before production.**

### 3. EFM Supervisor

- **Purpose / organizational responsibility:** operational quality control and supervisory handling of incident and intelligence records.
- **Business problem / appropriate activities:** correct incident information, progress authorized workflow, review profile associations, and maintain sensitive historical links needed to make a record coherent.
- **Current grants:** `incident.view`, `incident.edit`, `incident.review`, `report.view`, `entity.view`, `entity.sensitive.view`, `entity.create`, `entity.edit`, `entity.review`, `victim.view`, `victim.sensitive.view`, `victim.search`, `victim.create`, `victim.edit`, `victim.review`, `indicator.search`, `indicator.create`, `indicator.reveal`.
- **Current module reach:** full incident access/edit/review; reports (view but no export); full sensitive entity and victim profile access; entity/victim create/edit/review; indicator search/create/reveal.
- **Allowed now:** broad record correction, association maintenance and review; review/status/confirmation operations; sensitive information access.
- **Not allowed now:** incident creation by permission template, exports, user/reference administration, audit-list access.
- **Risks / overlap:** this is the broadest business-data role and combines maker-like edit/relationship work with checker-like review/confirmation. It can edit any incident, including other users' and closed records, because there is no record-level scope. It has full PII and indicator reveal. If one employee also receives EFM Manager, their additive grants include exports and all manager functions.
- **If removed / can another role absorb it?:** Manager lacks editing and sensitive reveal/create privileges; Officer lacks review permissions. Removing Supervisor would either block correction/review operations or require granting those powers to the manager/officer roles, increasing conflicts.
- **Scenario / disposition:** quality-check an officer's submission, correct an authorized record, and review linked identity/indicator associations. **Essential; retain but separate maker from checker and reduce sensitive access to need-to-know.**

### 4. EFM Officer

- **Purpose / organizational responsibility:** front-line registry operator who captures reported incident facts and links available historical records.
- **Business problem / appropriate activities:** create and submit incidents, search permitted historical information, register profiles/indicators, and carry out corrections if authorized by policy.
- **Current grants:** `incident.view`, `incident.create`, `incident.edit`, `entity.view`, `entity.sensitive.view`, `entity.create`, `entity.edit`, `victim.search`, `victim.create`, `indicator.search`, `indicator.create`.
- **Current module reach:** full incident listing/details/create/edit and import; People & Organizations with sensitive field access and create/edit; exact victim lookup and victim creation but no general victim browsing/review/edit; indicator exact search and create but no full value reveal.
- **Allowed now:** incident registration/draft submission; sensitive entity identifier view, entity create/edit; exact victim search/create; indicator search/create.
- **Not allowed now:** incident status review or confirmation; victim list/view/edit/review; indicator reveal; exports; user/reference/audit administration.
- **Risks / overlap:** an officer can edit any incident, not just their own draft, due to global `incident.edit`; can view sensitive entity fields; can create a victim with sensitive fields, but cannot browse the victim directory. Combining Officer with Supervisor or Manager defeats current review separation. Officer access to full entity identifiers may be broader than needed for routine registration.
- **If removed / can another role absorb it?:** moving registration to Supervisor would weaken maker-checker and overload reviewers. **Essential; retain as registrar, constrain editing to approved ownership/status scopes, and review entity-sensitive entitlement.**
- **Scenario / disposition:** register a manually reported incident, save a draft, link an existing profile/indicator, then submit it. Should not review, close, or confirm their own incident.

### 5. Read-Only EFM User

- **Purpose / organizational responsibility:** low-risk internal consumption of incident trends and masked historical information by staff who do not operate records.
- **Business problem / appropriate activities:** let approved management/coordination users see incident counts, reports and masked entity history without granting edit or export.
- **Current grants:** `incident.view`, `report.view`, `entity.view`.
- **Current module reach:** full incident/dashboard view, reports without export, masked entity profile browsing. No victim access, indicator search, create/edit/review, export, audit, reference or user administration.
- **Allowed now:** read incidents, management dashboard/reports, masked entity directory.
- **Not allowed now:** all mutations, sensitive data reveal, victim/indicator details, exports.
- **Risks / overlap:** the name is vague: it could mean an EFM viewer or a senior management observer. The same permission set includes full operational incident view, not only redacted summary. It can access reports, but not exports.
- **If removed / can another role absorb it?:** assigning Manager to non-operational management users would grant review and export; assigning Supervisor/Officer is excessive. This role therefore has a useful least-privilege purpose.
- **Scenario / disposition:** a designated non-operational EFM stakeholder reviews historical category distribution without changing records. **Useful and generally essential if such readers exist; consider renaming to “EFM Read-Only Viewer” only after organizational approval.**

## Current access matrix by module and action

Legend: **Full** = current corresponding view permission; **Masked** = response masks sensitive values; **Oversight** = separate redacted incident response; **Create/Edit/Review/Export/Admin** = specific current action permissions; **—** = no grant in the role template. Backend endpoints can impose further checks noted below.

| Module/action | System Administrator | EFM Manager | EFM Supervisor | EFM Officer | Read-Only EFM User |
|---|---|---|---|---|---|
| Dashboard and incident list/detail | Oversight | Full | Full | Full | Full |
| Incident create / Excel preview+commit | — | — | — | Create | — |
| Incident edit | — | — | Edit (global) | Edit (global) | — |
| Draft submission | — | — | Permission exists via `incident.create` only if multi-role | Submit own draft | — |
| Status review, rejection, closure, reopening | — | Review | Review | — | — |
| Fraud confirmation/reversal | — | Review | Review | — | — |
| Dashboard/report view | Dashboard only | Full | Full | Dashboard only | Full |
| CSV export | — | Export | — | — | — |
| People & Organizations | — | Masked | Sensitive | Sensitive | Masked |
| Entity create/edit/link | — | — | Create/Edit | Create/Edit | — |
| Entity association review | — | Review | Review | — | — |
| Victim directory/profile | — | Masked | Sensitive | Exact search only | — |
| Victim sensitive exact lookup | — | — | Search + sensitive reveal | Search, response masked | — |
| Victim create/edit/link | — | — | Create/Edit | Create | — |
| Victim claim/notification review | — | Review (masked) | Review (sensitive) | — | — |
| Indicator exact lookup/detail | — | Masked | Revealed | Masked | — |
| Indicator create/link | — | — | Create | Create | — |
| Reference data administration | Admin | — | — | — | — |
| User and role administration | Admin | — | — | — | — |
| Audit list | View | — | — | — | — |
| System status page | Authenticated route | Authenticated route | Authenticated route | Authenticated route | Authenticated route |

Additional backend rules: incident submission checks `registered_by_id`; import preview/commit share `incident.create`; historical report export requires `export.records`, `report.view`, and the relevant module-view grants. Admin oversight uses a dedicated permission, and linked sensitive information is not included in its detail response. `/api/health` and `/api/health/db` have no auth dependency; the latter returns only generic database connectivity.

## Role-specific answers

| Question | Source-based answer and recommendation |
|---|---|
| Are the current five roles sufficient? | They cover current technical functions, but not fully safe operational separation: record-level editing and reviewer independence are incomplete. Keep the five as a baseline; add an independent auditor profile only if assurance access is required. |
| Are any roles unnecessary? | None is clearly redundant. Read-Only has a distinct no-mutation/no-export use. Manager and Supervisor have overlapping review grants but distinct reporting vs operational editing responsibilities. |
| Should Supervisor and Manager remain separate? | Yes. Supervisors are operational quality control; Managers oversee outcomes and reports. Current shared `incident.review` dilutes this distinction and requires a business decision and future permission split. |
| Should System Administrator access investigation information? | Only approved redacted oversight. Current role has no profile/indicator reveal and no incident mutation. Keep that boundary; review the residual brief-description exposure. |
| Introduce Auditor/Compliance? | Recommended as a separate, non-operational role if Internal Audit/Compliance must use the application. It does not exist now. Do not simply grant it `audit.view` without agreeing whether audit summaries are sufficient and whether limited incident oversight is required. |
| Is Read-Only necessary? | Yes where non-operational users need visibility without changing records. Define the audience and whether its incident view is full or redacted. It currently has full `incident.view`. |
| Separate Officer and Analyst? | Not on current evidence. No separate analyst permission set or analyst-specific API workflow exists. Create one only if a distinct analyst responsibility and access boundary are approved; otherwise use task permissions or scoped access, not a new role label. |
| Smallest practical target? | System Administrator; EFM Officer/Registrar; EFM Supervisor/Reviewer; EFM Manager; EFM Read-Only Viewer. Add Independent Auditor/Compliance as a separately governed sixth profile only if required by the bank's assurance operating model. |

## Segregation-of-duties findings

### Existing controls

- A user with `incident.create` can save and submit a draft, but `submit_incident()` requires the registered-by user; a reviewer cannot submit another user's draft through the submit endpoint.
- Status transition rules are validated in the backend and require a reason.
- Incident confirmation/reversal requires a reason and is audited.
- Officers lack `incident.review` in the single-role template; Read-Only lacks mutation permissions.
- User deactivation prevents new authenticated requests. Current role permissions are reloaded from the database each request.
- There is no API endpoint for editing or deleting audit records.

### Gaps and unacceptable combinations

1. **Maker/checker is not guaranteed by identity.** Status and confirmation endpoints check `incident.review` but do not compare actor to `registered_by_id` or an assigned reviewer. An Officer+Supervisor/Manager user can submit and then review/confirm their own incident. A single-role Officer cannot do so, but role assignment currently permits the combination.
2. **Incident editor has broad object scope.** `incident.edit` does not restrict by creator, assignment, branch, or status. A reviewer can edit records outside their workload, and edits to closed/rejected records are not blocked by a state-specific rule in this API.
3. **Manager and Supervisor both hold review authority.** Both can reject/close/reopen and confirm/reverse using the same permission; there is no distinct final approval capability or supervisor-to-manager escalation rule.
4. **Administrator can assign additive roles.** The self-lockout guard prevents removing one's own Administrator role, but an administrator can retain that role and add a business role to themselves. This can bypass the intended technical/business separation.
5. **No explicit assignment workflow.** `assigned_officer_id` exists on the Incident model but no assignment route/UI, assignment authorization, or assigned-only query scope was found.
6. **No branch-level data access.** Branch is an incident attribute/filter; it is not an authorization boundary. Do not describe the system as branch-restricted.
7. **Audit independence is partial.** The app exposes audit read only and has no audit-edit API, but audit rows are not append-only at the database layer. System Administrator can manage accounts/references while reading audit. Database operators or privileged DB credentials could modify rows unless separately constrained.

### Recommended policy baseline (requires approval)

- A maker may create and maintain their own draft. Once submitted, ordinary content edits should be restricted to an approved correction path and recorded with reason.
- A reviewer must be a different named user from the registrar for review, rejection, closure, reopening and fraud confirmation/reversal. Enforce this in the service, not only the UI. Decide whether the same reviewer may perform final closure after prior review.
- Establish whether a second reviewer is needed for `is_confirmed_fraud=True`, reversal, closure, or reopening. Current code requires one reviewer and reason; it does not enforce multi-person approval.
- If a separate reviewer is operationally unavailable, require documented manager exception plus later independent review, captured in the audit trail. This is a compensating control, not currently implemented.
- Do not assign System Administrator together with business roles to the same user. Make an exception a time-bound, approved and monitored break-glass process outside routine role checkboxes.
- Do not assign Auditor/Compliance together with incident maker/reviewer, manager, or administrator roles. Auditors should not change the records they assure.
- If one person must hold both Supervisor and Manager duties due to staffing, require a second distinct reviewer for that person's own decisions and a periodic exception report. A second role is not independent review if the same person performs both actions.
- Do not implement assignment or branch restrictions until management defines whether work is branch-based, case/incident-assigned, or division-wide. Until then, be explicit that access is division-wide for each granted permission.

## Sensitive information recommendations

| Information class | Current observed exposure | Recommended target treatment |
|---|---|---|
| Incident metadata and history | Full `incident.view`; oversight projection for Administrator | Operational roles receive only data needed for role; keep oversight projection separate and tested |
| Brief/detailed narrative and control gaps | Full incident view; oversight hides detailed narrative/control gap but includes brief description | Treat narrative as potentially personal/sensitive; provide data-entry guidance, minimize unneeded PII, decide if oversight may see brief text |
| Victim name, customer/account/contact references | `victim.sensitive.view` controls decrypt/reveal; Manager gets masked view; Supervisor has reveal; Officer has exact search/create but not reveal/list | Need-to-know reveal; mask lists/search results; require reason/audit for sensitive reads; define whether record linkage counts as access |
| Entity identity and identifiers | `entity.sensitive.view` controls sensitive profile projection; Officer and Supervisor have it | Review Officer's broad reveal need; separate ordinary profile view from exact protected lookup/reveal if justified |
| Indicator values | `indicator.reveal` only Supervisor; search is exact and type-scoped for Manager/Supervisor/Officer | Preserve exact-match HMAC lookup; reveal only for a task; audit reveal; no unrestricted browse |
| Financial loss/recovery | Visible in full incident view and grouped by currency on dashboard/report; oversight incident view includes financial fields | Treat as confidential financial information; expose aggregates to approved oversight, row-level figures only by business need; never combine currencies |
| Supporting evidence | Existing model is metadata only; no evidence upload/retrieval API in inspected routers | No role can be granted file access through current modules; design separate protected storage/access policy before implementation |
| Audit events | `audit.view` only Administrator; API list returns actor, action, type, ref, time, not JSON value details | Give independent assurance a read-only view; redact sensitive values; protect retention/integrity separately at DB/operations layer |
| Reports/exports | Manager has `report.view` + `export.records`; Supervisor/Read-Only report view only; Administrator no report/export | Separate report view from each export scope; approve recipient, data fields, retention and audit. Do not add exports to Auditor by default |

Role alone is insufficient for future high-risk data. Evaluate resource-level and, if approved, branch/assignment scoping. The present schema includes a responsible branch and unpopulated/unsupported assignment workflow, but the API uses neither as a general access-control filter.

## Framework alignment (design principles, not compliance claims)

- **NIST RBAC concepts:** retain named roles mapped to permission sets, but reduce incompatible role combinations and add scope/context checks where justified. Avoid user-specific permissions without governance.
- **NIST SP 800-53 Rev. 5:** the recommendations map conceptually to AC-2 (account management), AC-3 (access enforcement), AC-5 (separation of duties), AC-6 (least privilege), AC-16 (security attributes), AU-2/AU-3/AU-9/AU-12 (auditable events, content, protection and generation). Mapping does not establish control implementation or compliance.
- **ISO/IEC 27001:2022 and ISO/IEC 27002:2022:** use documented access control, identity lifecycle, privileged access, segregation, logging/monitoring, information classification and privacy controls under the bank's ISMS. This source review does not establish certification or conformity.
- **Bank governance:** role design must be approved by EFM process owners, IAM/HR, Information Security, Records Management and Internal Audit. MFA/SSO, staff transfer evidence, recertification, break-glass approval, export handling and separation are organizational and deployment controls as well as application controls.

## Decisions requiring approval

1. Who is maker, operational reviewer, final approver, and status-transition authority? Are Manager and Supervisor distinct approvers, and which transitions may each perform?
2. Must every review, rejection, closure, reopening, confirmation and reversal be performed by someone other than the incident registrar? Which actions need a second approver?
3. Is editing after submission allowed, by whom, at which statuses, with what reason and notification/history requirements?
4. Is incident access division-wide, assigned-user scoped, branch scoped, or a combination? How should transfers and absence coverage work?
5. Should Officers retain decrypted entity identifiers? Which business tasks justify victim sensitive access and which exact searches should be permitted?
6. Which management roles can see incident narratives and row-level loss amounts? Which data can be exported and for what retention/use?
7. Does Internal Audit/Compliance need an application account? If yes, what can it see: audit index, incident oversight, reports, or restricted record samples? Confirm separation from operational roles.
8. Is Read-Only intended for EFM staff, management, or another audience? Should its incident view remain full `incident.view` or become redacted?
9. Are multiple roles allowed at all? If yes, which compatible combinations, approval workflow, expiration and review evidence are mandatory?
10. Who approves break-glass access and periodic recertification frequency? How are emergency actions independently reviewed?
11. Confirm existing user-role assignments and role names from the approved IAM/user inventory before a transition; no database assignment inventory was read in this assessment.

## Recommendation

Retain the five current role concepts provisionally. Define Officer as maker/registrar, Supervisor as operational reviewer, Manager as management/reporting oversight (with any final approval authority explicitly decided), System Administrator as technical/reference/user administration plus redacted oversight, and Read-Only as non-operational masked viewer. Add a separate Independent Auditor/Compliance role only after Internal Audit and the records owner approve its scope. Do not add an Analyst role on current evidence. Do not change the permission matrix until the decisions above are recorded.

## Victim-information access: verified current state

This is a source-code assessment; it did not inspect live user assignments or query an application database.

| Role | Current victim permissions | What the role can currently do | Practical consequence |
|---|---|---|---|
| System Administrator | None | Cannot use victim list, search, profile, create, edit, or review APIs | Technical administration does not implicitly reveal customer PII; keep this boundary |
| EFM Manager | `victim.view`, `victim.review` | Browse profiles with masked identifiers; review claim/notification status; cannot exact-search or reveal PII | `[restricted]` is expected with current grants |
| EFM Supervisor | `victim.view`, `victim.sensitive.view`, `victim.search`, `victim.create`, `victim.edit`, `victim.review` | Browse, exact-search, reveal, create, edit/link/unlink, and review | Broad division-wide access; no incident/branch scope check currently narrows it |
| EFM Officer | `victim.search`, `victim.create` | Create and exact-search; response fields remain masked; cannot browse or edit | May register a victim but cannot see the full name from the resulting profile under current grants |
| Read-Only EFM User | None | No victim endpoint access | Stricter than masked read-only access; do not broaden without audience approval |

Endpoint enforcement in `backend/app/api/victims.py`: list=`victim.view`; protected exact search=`victim.search`; create=`victim.create` (plus `incident.view` when linking at creation); detail accepts either `victim.view` or `victim.search`; update/unlink=`victim.edit`; review=`victim.review`; link=`victim.create` or `victim.edit`. `victim.sensitive.view` only controls field decryption. Backend checks are authoritative, but the profile endpoint's `victim.search` alternative means an Officer with a known UUID can read a masked profile and linked incident summaries. It does not reveal PII.

The current schema stores victim creator and optional branch, and incidents store registrar, optional assigned officer, and branch. It does not define each user's branch membership, a consistent victim-to-incident authorization policy, or a purpose/exception grant. Victim APIs currently do not enforce creator, assignment, branch, or incident relationship scope. Current grants are therefore division-wide within each permission. Do not describe them as assigned-case controls. Manager review is similarly not resource-scoped.

Victim PII is encrypted at rest and exact-match fields use HMAC lookup. The service masks values unless `victim.sensitive.view` is present. It audits sensitive profile reads, but list/search/incident-detail routes previously lacked victim-specific result-level audit events. This increment adds value-free `VICTIM_SENSITIVE_VIEWED` events for sensitive list results and victim records revealed through incident detail, and `VICTIM_SENSITIVE_SEARCH_RESULT_VIEWED` for exact-search results. Audit payloads contain record references/context, never the search value or decrypted fields. This does not make the audit store tamper-proof.

### Role-specific business assessment

- **System Administrator:** maintains accounts, approved references and system operation. It needs no customer name/account/phone for technical administration. Current denial is appropriate. Broadening access would turn technical privilege into customer-data access without operational need.
- **EFM Manager:** provides division oversight, review accountability and management reporting. Masked profiles and status review are current; full PII may be needed for a documented escalation, but that need and scope are not approved. Keep masked pending approval.
- **EFM Supervisor:** performs operational quality control and record coordination. Current full reveal and mutation permissions support that function, but global reveal/edit/review without ownership/assignment scope creates excessive-access and self-review risk. Target scoped access after policy approval; do not silently change grants now.
- **EFM Officer:** registers incident facts and links victims. Exact HMAC search and create support this; inability to see the just-created victim's name obstructs correction and incident work. Scoped reveal for a victim created by the officer or linked to an incident they are authorized to handle is reasonable to consider, but registration alone does not justify global reveal.
- **Read-Only EFM User:** serves a named non-operational audience. It currently has no victim access. If management wants historical review, start with masked incident-linked summaries; full data is not appropriate by default.
- **Independent Auditor/Compliance:** no such role exists. It should not borrow Manager/Admin credentials. Introduce only if Internal Audit/Compliance approves direct access; default to read-only, masked, and scoped audit evidence.

**Conclusion:** retain the five roles as the current baseline, but the victim model is not sufficiently scoped to claim need-to-know access. The immediate safe improvement is record-level access auditing. Grants of full victim fields to Officers or Managers, changes to current Supervisor reveal, and a new Auditor role require EFM, IAM, Information Security, Privacy/Records and (where applicable) Internal Audit approval.

## Organizational access implementation delta (source-only)

The continuation branch adds `EFM` and `DEPARTMENT` categories to database-backed role definitions, while preserving the original five EFM roles as starting templates. An active Department Request Participant template is added by new revision `0013`; existing user-role and role-permission associations are not rewritten. Role and permission management is integrated into User Administration. `AppUser` remains the only account identity, and category is derived from active role assignments rather than duplicated on the user row.

Backend role configuration prevents Department roles from receiving non-coordination permissions, blocks custom role grants of protected administrative/sensitive permissions, and requires active department membership for effective Department User permissions. Legacy system role permissions are preserved; role editing may retain or remove sensitive grants already on that role, but cannot add new sensitive grants. The protected System Administrator role cannot be changed, self-privilege changes are blocked, assigned roles cannot be deactivated, and the final active System Administrator cannot be removed.

The coordination service applies Department-category scoping independent of `view_all`, minimizes Department User projections, and checks current active membership. Fraud Type ownership provides a current routing recommendation but is not required to create a request: without a mapping, the EFM requester may select an active department. Routing outside a configured or conflicting map requires existing assignment authority and a reason. Department access is request assignment plus active membership, not all incidents of the type. No EFM role grants changed and no department notifications were added.

**Verification boundary:** revision `0013` was not applied and no database was queried. A live user-role inventory, real-account migration, authenticated browser session, and PostgreSQL upgrade/schema verification remain unverified. The role, department and coordination defaults are implementation choices requested for this development task, not evidence of EFM/IAM/Information Security approval. Complete the named-role UAT and approval gates above before operational rollout.

## Increment 15 current-source correction

An earlier paragraph states that request creation requires an effective Fraud Type owner and restricts recipients to the mapped departments. That described the earlier implementation and is superseded: no effective map permits manual choice of an active department; outside/conflicting configured routing requires the existing assignment permission and a reason. Department User visibility remains actual-assignment plus active-membership scoped. No role grants changed. Refer to `INCREMENT_15_IMPLEMENTATION_STATUS.md`; management/IAM policy approval remains open.
