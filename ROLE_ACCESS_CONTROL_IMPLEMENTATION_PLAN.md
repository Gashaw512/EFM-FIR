# EFM-FIR Role and Access Control Implementation Plan

**Status:** this plan records required governance gates. A development implementation of the organizational access model is now present on this branch, but it has not been applied to a database or approved for operational rollout. See the implementation status appended below.

## Victim access work item (source assessment and safe audit increment)

- Current behavior is recorded in `ROLE_ACCESS_CONTROL_ASSESSMENT.md`; Manager and Officer PII masking is expected under today's templates. Do not add `victim.sensitive.view` to either role without the signed policy decision.
- Implemented without a permission or schema change: sensitive exact-search results, sensitive directory rows, and victim details revealed through an incident now produce per-victim audit references. The audit context excludes searched values and decrypted data.
- Added synthetic API regression assertions for role-based masking/denial and per-record sensitive-search/incident-detail audit.
- Remaining implementation is gated: define owner/assignment/branch scope; centralize resource authorization across list, exact search, profile, edit, review, link/unlink, incident details, reports and exports; decide scoped reveal for each role; add allow/deny tests; only then adjust grants.
- No database operation or migration is needed for the audit increment. Do not run the database-backed tests until `TEST_DATABASE_URL` is verified as an isolated disposable PostgreSQL database.

## Decisions required before changing permissions

1. Approve the target role catalogue and intended audience for Read-Only.
2. Decide whether Supervisor or Manager performs each review, rejection, closure, reopen and fraud-confirmation action; specify if a second approver is required.
3. Approve the self-review prohibition and post-submission correction path.
4. Decide division-wide versus incident-assignment and/or branch-scoped access.
5. Approve sensitive victim, entity and indicator reveal/search audiences and narrative visibility.
6. Decide whether Internal Audit/Compliance receives an application role and define its scope.
7. Approve a single-primary-role default, incompatible combinations, temporary coverage, emergency access and role-change approval.
8. Confirm whether exports are management-only and which report classes each role may export.
9. Approve how current users will be mapped after a read-only assignment inventory. No user assignment data was inspected.

Record approver, decision date, conditions and change reference in `BUSINESS_DECISIONS_FOR_ACCEPTANCE.md` before implementation.

## Controlled technical phases

### Phase A — policy and current-state baseline

- Obtain a read-only user/role assignment report from an authorized environment; do not use or print sensitive account data in development.
- Review all route permission dependencies and report/profile response schemas against approved role duties.
- Convert the approved role matrix into test fixtures and explicit allowed/denied API cases before modifying grants.
- Confirm which source-controlled seed/sync paths modify role grants (`sync_rbac`, seed script, administrator bootstrap) and require change review.

### Phase B — high-risk control gaps

Subject to approved policy:

- Add centralized resource policy helpers for incident ownership, status, assigned reviewer and branch scope. Avoid route-by-route divergent checks.
- Add an explicit reviewer-vs-registrar check to every approved review/approval/confirmation action.
- Separate incident correction, review, final approval, close/reopen and confirmation permissions only to the granularity that management approves.
- Prevent incompatible role assignments and self-granting privileged roles in backend user-management service; frontend checkboxes should reflect the same allowed combinations.
- Make role changes auditable with actor, target, old/new roles, approver, reason and effective time; immediately revoke relevant sessions if required by the approved policy.

### Phase C — data scoping and independent assurance

- Implement assignment/branch filtering only after ownership policy is approved; apply consistently to details, lists, dashboard aggregates, historical search, exports and related-profile navigation.
- If approved, add the Auditor/Compliance role with read-only audit access and any approved redacted incident scope. Do not grant operational role combinations.
- Review residual sensitive content in brief descriptions, report rows, audit messages and exports; apply field policies centrally.
- Make audit storage append-only/tamper-evident through approved database privileges, external protected log destination, or reviewed integrity mechanism. Do not claim tamper-proof until tested.

### Phase D — compatibility and rollout

- Decide whether any new `roles`/approval/effective-date schema is essential. If yes, prepare a new forward-only Alembic migration, test only on isolated PostgreSQL, and do not apply it to the configured/production database without explicit approval.
- Keep old roles and mappings until a dry-run demonstrates every active user receives the approved least-privilege target. Do not delete role records or user associations as a cleanup shortcut.
- Apply grants via a reviewed controlled migration/administrative command with an exportable pre/post mapping and rollback evidence. Add tests for the migration and sync behavior.
- Pilot with synthetic accounts for each role, then named UAT accounts; monitor denials, sensitive reads and exports before wider use.
- Complete independent security review and business sign-off before production.

## Affected components if approved

| Area | Likely work | Compatibility/safety note |
|---|---|---|
| `backend/app/core/permissions.py` | Approved role templates and narrower action permission codes | Existing templates are source-controlled and sync logic rewrites known role grants |
| `backend/app/services/rbac.py` | Role template version/reconciliation reporting; preserve audit trail | Avoid silent permission resets during seed or bootstrap |
| `backend/app/api/deps.py` and a shared policy service | Central resource/field authorization | Continue backend default-deny; apply identical rules to every route |
| Incident API/service/schema | Self-review, allowed edit statuses, transition authority, ownership/assignment filters | Do not change workflow until action matrix is approved |
| Entities/victims/indicators and reports | Field-level masks and scoped query/export behavior | Preserve HMAC exact matching, encryption, audit and existing records |
| User API/service/schema and `AdminUsers.tsx` | Primary role/incompatible grants, approvals, effective dates, role-change reason | UI alone cannot prevent privilege escalation |
| Database/migrations | Only for approval/effective-dated grants, assignment scope or role-template audit if needed | No destructive rewrite; assess data mapping and add a new migration only when necessary |
| Audit service/model/operations | Role assignment and sensitive access events; integrity controls | App has no audit mutation API, but DB append-only enforcement is absent |
| Tests | Matrix, object-level, self-review, sensitive masking, multi-role conflict, migration tests | PostgreSQL tests only on verified isolated target; current fixture resets its target schema |
| Frontend navigation/pages | Reflect `/auth/me` permissions and explain available actions | Visibility is presentation, never authorization |
| Documentation/UAT | Approved matrix, user mapping, recovery and evidence | Distinguish source-tested from business-approved and runtime-tested |

## Acceptance gates

- EFM management and control owners sign the action/transition matrix.
- IAM/HR confirms role-to-job mapping, joiner/mover/leaver control and privileged-role approval.
- Information Security and Privacy approve sensitive field scopes, search behavior, audit and export policy.
- Internal Audit approves its own independent access model if an Auditor role is introduced.
- Backend API tests pass for every allow and deny row, including object-level and self-review cases.
- Frontend TypeScript checks/build pass and UI visibility matches API permissions.
- Migration/grant changes pass on verified isolated PostgreSQL; target revision and user assignment inventory are confirmed read-only before deployment.
- Named-role UAT confirms real workflows and demonstrates denied direct API requests.
- Production controls for MFA/SSO, session revocation, rate limiting, audit integrity, monitoring, backup and incident response are independently signed off.

## Development implementation status (2026-11-30)

- The current branch implements database-backed role categories/configuration in forward-only revision `0013`, preserves the five original EFM role templates and existing assignments/grants, and derives EFM/Department category from active roles.
- User Administration now contains user and role administration. Role permissions are selected from the code-owned catalogue; Department roles are request-only. Department membership is required for effective Department User access. User/role/membership changes continue through existing audit mechanisms.
- Persistent coordination now has a Department User queue/detail projection and service-level membership scope. EFM request creation validates the incident Fraud Type's effective primary/supporting owner and fails closed for missing/conflicting ownership. No new roles beyond the minimum Department Request Participant template, permissions, or tables are introduced.
- Legacy system role sensitive grants remain compatible; administrators may retain or remove existing sensitive grants but cannot add new sensitive grants through role configuration. Department category is additionally hard-limited at permission resolution and service scoping.
- This implementation has not been applied to any database. It does not constitute authorization from business, IAM/HR, Information Security, Privacy/Records, or Internal Audit. Deployment remains gated by assignment inventory, migration review, approved department/ownership values, named-role UAT, and the existing acceptance gates above.

## Current status

**Assessment/design complete; implementation pending approval.** The assessment identifies immediate policy and technical risks but changes to grants could either broaden access or disrupt existing staff. No permission changes are safe to infer solely from the current repository. Existing role definitions and user assignments are preserved until the required decisions and authorized assignment inventory are available.

