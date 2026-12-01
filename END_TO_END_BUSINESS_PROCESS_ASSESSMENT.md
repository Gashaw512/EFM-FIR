# EFM-FIR End-to-End Business Process Assessment

**Assessment date:** 25 November 2026  
**Basis:** Source inspection of frontend routes/pages, FastAPI routes and service functions, SQLAlchemy models, permission catalog, and existing business/UAT documents. No application database was queried. The frontend production build and `git diff --check` were executed for the workspace changes; browser role testing and database-backed tests were not performed.

## Executive assessment

EFM-FIR currently works as an incident registry with historical relationship lookup, review status changes, and management reporting. It does **not** yet provide a complete departmental fraud-case coordination lifecycle. The current app can record an incident, link reusable profiles and indicators, search historical records, change incident status, review fraud confirmation, and report on records. It cannot operationally assign a department or employee, create investigation tasks, collect department responses, manage evidence, track reassignment, or issue overdue-task escalations.

The data model contains `assigned_officer_id`, `reporting_department`, `investigation_status`, `InvestigationNote`, `EvidenceMetadata`, and `RelatedIncident`. These fields/tables are not equivalent to working user workflows: there are no assignment, note, evidence, or explicit related-incident management APIs/UI. The dashboard's “requiring follow-up” queue queries `InvestigationNote.follow_up_date`, but no API creates or edits those notes. It is therefore not a dependable task or overdue queue.

Do not represent the current product as a complete case-management platform. Keep Clari5 independent: alert creation and fraud monitoring remain external; an optional Clari5 Alert ID is recorded manually.

## Module-by-module current capability and purpose

| Module | Business purpose and primary users | Current create/manage and retrieve actions | Connections and overlap | Actual gap / disposition |
|---|---|---|---|---|
| Dashboard | Operational and management awareness for users with incident view or oversight | Database-backed summary, status/category/channel/branch/time and currency-separated charts, recent incidents, high/critical and awaiting-review lists, filters and drill-downs | Drills to the Incident Registry; shares filters with charts, summary, recent list and work queues | Useful as the quick overview. It does not show department ownership or task SLA because those workflows do not exist. The follow-up queue is backed by note dates, not managed assignments. Keep separate from reports. |
| Incident Registry | Primary place to register, import, find, and manage incident records; EFM Officers and authorized reviewers | Create/save draft/submit; generated `WEG-{type code}-{sequence}` reference; optional branch and Clari5 reference; filtering, sorting, pagination; Excel/CSV mapping, preview, partial import, duplicate checks and row reports | Opens Incident Details; feeds dashboard, reports, profiles, and Historical Intelligence | Central module and single incident record. Submission validation requires date, category, summary, severity, currency, financial loss, and recovery. Registration currently initializes loss/recovery as `0.00` and currency as `ETB`; this makes “unknown” look like zero and needs a records-owner policy decision before changing. `incident_date` is assigned from detection date; occurred/detected/registered semantics are not fully separate. Keep primary. |
| Incident Details | Authorized central view for one record | Compact identity/status summary and tabs for Overview & finances, People & victims, Identifiers & connections, and History & review; edit, draft submission, status change, fraud confirmation, association search/link, related incident navigation, status history, and authorized recent audit | Contextual links to entity, victim, and indicator profiles; related incidents show shared entity/victim/indicator or explicit relationship sources | The page now avoids rendering every section as one long page. The one-record view is not a task workspace: there is no assignment, investigation note editor, evidence workflow, or closure decision record beyond status history/audit. |
| Historical Intelligence | Central cross-record lookup for incidents, people/organizations, victims, and exact indicator values | Permission-gated search modes, incident filters, protected exact identifier matching, paginated results, relationship-source explanations, and links to original records | Connects Registry, entity/victim profiles, and indicator history | Correct home for cross-record discovery. Indicator exact matching also exists in the indicator register; preserve both useful contexts, but explain their different purpose. Search does not create or merge records and is not automated detection. |
| People & Organizations | Reusable profiles of individuals, organizations, and unknown parties recorded in relation to incidents | Profile list/search/detail, protected identifiers, incident-specific role/source/evidence/confidence/status, review history, profile update, association create/update/review | IncidentEntity associations connect one profile with multiple incidents; identifiers can be linked and profile history shows incidents | Distinct from a victim record. Association is not a finding of guilt. Keep as a separate directory and preserve incident-specific roles/status. Duplicate review is not automatic merge. |
| Victim Registry | Reusable records for people or organizations affected by fraud | Protected profile creation, exact identifier search, detail/edit, claim/notification review, incident link/unlink, linked-incident exposure/loss/recovery display; the profile now shows associated indicator type/value subject to `indicator.search`/`indicator.reveal` | IncidentVictim records preserve incident context; VictimIndicator records connect reusable identifiers; indicator profiles link back to victim and incidents | Keep separate from People & Organizations: customer PII, affected-party purpose, claims/notification fields, encryption, and permissions differ. Do not merge the underlying records. Victim search is exact/protected; name-search policy remains unresolved. |
| Identifiers & Indicators | Reusable protected identifiers/indicators and profile-level historical review | Encrypted values with HMAC exact lookup; register/reuse; link to incidents, entities, and victims; open profile to review links and direct/indirect related history; reveal is permission controlled and audited | IncidentIndicator, EntityIndicator, and VictimIndicator connect records; exact lookup is also available in Historical Intelligence and Incident Details | Keep the registry, APIs, data relationships, and profile route. Do not keep it as a duplicate top-level sidebar destination: Historical Intelligence is the discovery workspace and incident/profile details are the natural linking context. The authorized register remains reachable from Historical Intelligence and contextual links. No indicator update/deactivate/unlink lifecycle endpoint was found; define one only after a records-owner policy decision. |
| Reports & Analytics | Detailed filtered reporting and authorized exports for management/operations | Incident CSV, summary CSV, and historical relationship CSV with filters and export permission checks | Uses the same database records as dashboard and registry; outputs link conceptually back to records | Distinct from Dashboard: dashboard is current operational awareness; reports are selected, filtered, exportable analysis. Current reports do not provide department response/SLA performance. Verify every selected filter and CSV against an isolated synthetic dataset before acceptance. |
| Reference Data | Controlled maintenance of approved registration values; authorized administrators | Manage fraud types/codes/subtypes, branches and reporting channels; active/inactive state and safe historical reference use; status values remain application-controlled | Drives registration choices, ID generation, filters, and reports | Keep separate administration. Departments are not currently a configurable reference directory. Do not turn branch into department or infer one from the other. |
| Audit Trail | Accountability and review of recorded user/security/data events | Permission-controlled, searchable/paginated audit list; incident detail shows a recent authorized excerpt and link to full trail | Cross-cutting record references connect audit events to records/actions | Useful and necessary. Application-level logging exists, but database-level append-only/tamper-evident enforcement is not established. Do not claim immutable audit protection. |
| User and Role Management | Account lifecycle and current fixed role assignment; system administrators | Create/update/activate/deactivate users, assign existing roles, list roles/users | Permission grants are resolved by backend on each request; frontend route visibility is not the security boundary | Keep separate. There is no department membership, department coordinator, or responder scope. Existing five roles are not a department task access model. Do not add roles/grants before bank approval. |
| System Status | Basic service availability visibility for users/administrators | Frontend reads health/status checks | Operational support, not incident content | Keep as a small operational destination if users need it. It is not monitoring/alerting, service-level observability, backup status, or disaster-recovery proof. |

### Module purpose and navigation recommendation

Recommended top-level navigation:

1. Dashboard — operational overview.
2. Incident Registry — record entry, import, search, and lifecycle.
3. Historical Intelligence — cross-record discovery.
4. People & Organizations — reusable associated-party profiles.
5. Victim Registry — affected-party records with distinct privacy controls.
6. Reports & Analytics — filtered analysis and exports.
7. Reference Data — approved business values.
8. Audit Trail — accountability.
9. User and Role Management — account administration.
10. System Status — service availability.

Keep Identifiers & Indicators as a protected directory/profile capability, not a duplicate top-level search destination. Historical Intelligence owns cross-record exact search; Incident Details owns incident-specific discovery/linking; entity and victim profiles show their authorized indicator associations; the directory supports register/profile maintenance and remains accessible contextually. This removes navigation duplication without deleting functionality or changing the route/API/permission.

People & Organizations and Victim Registry should remain separate modules and data models. Their common real-world subject (a person or organization) does not make their business role equivalent: one describes an associated party in a fraud incident; the other describes an affected customer/person/organization and protected customer information.

## Current end-to-end workflow

```mermaid
flowchart LR
  S[External detection or report: Clari5, branch, CBS, ATM/POS, mobile, other approved channel] -->|Manual channel and optional Clari5 Alert ID| R[Incident Registry: create with generated EFM-FIR ID]
  R --> D[Save Draft or Submit]
  D --> V[Incident Details: review core information and finances]
  V --> P[Link or create People & Organizations profiles]
  V --> Y[Link or create Victim records]
  V --> I[Link/reuse protected indicators]
  P --> H[Historical Intelligence: discover shared records and incidents]
  Y --> H
  I --> H
  H --> V
  D --> W[Existing status transitions and review]
  W --> C[Closed status, if permitted by current incident.review grant]
  V --> A[Audit Trail]
  V --> M[Dashboard and Reports]
  H -. "No department task workflow yet" .-> T[Proposed: assignments, responses, due dates, review and escalation]
  T -. "Requires approved policy and implementation" .-> W
```

The solid path is supported by existing code; the dashed task path is proposed and not implemented. Detection is not performed by EFM-FIR. Branch/CBS/ATM/POS/mobile and other channels are recorded as references; there is no Clari5 integration dependency.

## Lifecycle and responsibility findings

| Lifecycle stage | Current support | Gap / control consideration |
|---|---|---|
| Detection/report intake | Reporting channel, detection date, optional branch and manually supplied Clari5 Alert ID can be recorded | No source integration or alert ingestion; correct boundary because Clari5 remains separate. Occurrence date is currently populated from detection date; date semantics need owner approval. |
| Register and persist | Backend generates a type-coded unique ID; registration supports draft/submit; importer preserves source IDs/provenance and incomplete values | New-registration financial defaults (`ETB`, loss `0.00`, recovered `0.00`) may represent unknown as zero. Decide required-vs-unknown rules before editing. |
| Initial review | Existing status flow remains backend-transition-controlled. Increment 15 rejects a registrant's transitions to Under Review, Pending Approval, Rejected, or Closed and rejects registrant fraud confirmation/reversal by user ID. Reopening remains a separately permitted status transition. | `incident.review` is still shared by Manager and Supervisor and no distinct final approval/closure permission exists. Role composition remains additive for other actions. This service-level maker restriction is implemented but PostgreSQL/browser/UAT verification and bank approval of full maker-checker rules remain pending. |
| Assign responsibility | `assigned_officer_id` and `reporting_department` fields exist in the schema | No assignment API/UI, department directory/membership, ownership queue, assignment history, or reasoned reassignment. `assigned_officer` is not an assignment workflow. |
| Investigate and document | Detail fields include description/control gap; `investigation_status` is returned read-only; tables exist for `InvestigationNote` and `EvidenceMetadata` | No note/findings CRUD, follow-up action CRUD, evidence upload/storage/download authorization, departmental response, return-for-clarification, or consolidated conclusion API/UI. Do not treat model scaffolding as a delivered capability. |
| Link reusable information | Incident-person/org, victim, and indicator links; association review/role update for entity; direct/indirect historical links and related incident navigation | Victim unlink is permission-gated/audited. Entity removal and indicator unlink/deactivation require an approved policy; relationship history and non-culpability meaning must remain. |
| Follow-up and escalation | Dashboard follow-up count/list queries investigation note follow-up dates | No way through the API/UI to create/manage those follow-ups; no scheduler, notification, due date per assignment, escalation event, recipients, or escalation history. There is no automatic escalation today. |
| Resolve/close/reopen | Reasoned status transitions are stored in status history and audit; fraud confirmation/reversal has separate endpoint/boolean | Closure is just a status transition under `incident.review`; no closure checklist, resolution decision model, closure reason structure, outstanding-task guard, or independent maker-checker. Do not automatically close or reassign on overdue. |
| Oversight/report | Dashboard, reports, filters, currency separation, audit, incident history | No department performance or outstanding response analytics. Audit has no verified database-level tamper-evidence. Reports require filter/data reconciliation UAT. |

## Existing role boundaries (source-defined)

The current permission catalog has five roles and backend `require_permission` checks. This describes existing grants, not recommended departmental job roles.

| Existing role | Relevant current capability | Boundary/gap for a future coordination process |
|---|---|---|
| System Administrator | Redacted incident oversight, user/reference management, audit view | No automatic victim/entity/indicator reveal; must remain technical administration unless approved least-privilege grants are designed. |
| EFM Manager | Incident review, reports/export, masked entity/victim view, entity review, indicator exact search | Cannot create incidents under current template; shares review authority with Supervisor; no task/department authority. |
| EFM Supervisor | Incident create/edit/review, sensitive entity/victim access, profiles/indicator management | Existing role template has broad review and sensitive-data grants; no ownership scope or independent closure distinction. |
| EFM Officer | Incident create/edit, entity create/edit, victim exact-search/create, indicator create/search | No incident review grant under the standard role. No assignment/department task capability. |
| Read-Only EFM User | Incident/report view and masked entity view | Does not have victim or indicator access by default; “read-only” is not universal visibility. |

The backend permission check is authoritative. Sidebar visibility and frontend controls do not replace endpoint checks. No role or permission changes are part of this assessment.

## Priority recommendations

### Critical — before representing EFM-FIR as complete case management

1. **Approve the operating model:** confirm the EFM owner, department directory source, pilot departments, and whether one primary department plus parallel supporting assignments is required. Keep branch distinct from department.
2. **Approve maker-checker and closure:** define who may review, return, approve, confirm/reverse fraud, close, and reopen; define self-review/self-approval restrictions, including users with multiple roles. Enforce in backend services, not only UI.
3. **Approve missing-versus-zero financial rules** for new registration, required recovery values, occurred/detected/registered date semantics, and historical import reference handling. Preserve current records and values.
4. **Design access scope before department access:** decide if department users see only assigned task data, whether they may view incident summary, and whether victim PII, identifiers, evidence, other department responses, and financials are separately restricted. Establish joiner/mover/leaver and transfer handling.

### High — minimum practical departmental coordination release, after decisions

1. Add controlled department reference and audited user-to-department membership.
2. Add incident-child assignments with stable task reference, department, requested action/deliverable, priority, due date, creator, status and owner; retain assignment/reassignment history and reason.
3. Add department coordinator delegation to a named responder within their department; prevent unauthorized cross-department access at every API.
4. Add dated response/findings submissions, prior submission retention, return-for-clarification with reason, and EFM review/acceptance. Task completion must not close the incident.
5. Add approved evidence storage integration. `EvidenceMetadata` alone is not file storage; define malware scanning, upload limits, hashes, access/download audit, retention, and backup before use.
6. Add overdue/escalation only after calendar, start/pause, thresholds, recipients, notification service, retry/idempotency, and override rules are approved. Overdue should not automatically reassign, close, or alter incident classification/status.

### Medium — management intelligence after operational data is reliable

- Dashboard and reports for open assignments, overdue tasks, department response times, returned work, accepted responses, and closure aging.
- Keep amount loss/recovery by currency; drill through aggregate figures only to records the user may access.
- Reconcile reported totals against approved source records and define denominator/time-window rules before performance comparisons.

### Low — convenience after core workflow acceptance

- Department queue shortcuts, reminder preferences, bulk authorized report exports, and optional suggested department routing. Automatic employee selection is not recommended without authoritative staffing, workload, skills, availability, and fairness data.

## Business decisions required before schema/workflow implementation

Use `CASE_MANAGEMENT_REQUIREMENTS_WORKSHOP.md` and `BUSINESS_DECISIONS_FOR_ACCEPTANCE.md` to record owners and approvals. At minimum decide:

- What constitutes a case versus an incident; can one case have multiple incidents, or does each task always remain under one incident?
- Primary/supporting department meaning and who selects/changes it; authoritative department source and manager/coordinator membership.
- Who creates, assigns, reassigns, extends, submits, reviews, returns, and accepts assignments; required reasons and audit history.
- Due-date calendar/time zone, start/pause states, escalation thresholds/recipients, notification system, and override authority.
- Which incident fields and linked PII/indicators/evidence are visible to a department; whether other departments see each other's responses.
- Maker-checker, self-review, fraud confirmation/reversal, closure/reopen authority, closure prerequisites, and record ownership after submission.
- Required/unknown financial values, recovery semantics, date semantics, and which legacy reference values may be resolved.
- Evidence file types, storage system, retention/legal hold, malware scanning, downloads, and disaster recovery.
- Approved KPIs and departmental performance definitions.

## Implementation and verification record for the current usability increment

- Implemented compact Incident Details summary and accessible panels for overview/finances, people/victims, identifiers/connections, and history/review. Existing permission-gated content and API actions were retained; oversight summary does not expose branch, assigned officer, or Clari5 reference.
- Removed the duplicate Identifiers & Indicators top-level sidebar item; retained `/indicators`, API endpoints, permission guards, HMAC exact search, data relationships, and contextual access from Historical Intelligence and profiles/incidents. The Historical Intelligence action now says “Manage indicator records.”
- Victim profile now returns linked indicator references only to users with existing `indicator.search`; values are masked unless the caller has `indicator.reveal`. Reveal/association access is audited without storing the indicator value. Authorized users can exact-check and associate an existing or new reusable indicator through the existing indicator API; its existing permission checks remain authoritative.
- No database or migration, role/grant, or production record changed. The victim detail response has an additive `associated_indicators` field.
- `npm run build` (TypeScript plus Vite production build): passed before the victim-profile addition; rerun after the final source changes is pending. `git diff --check`: previously passed; rerun after final source/doc changes is pending.
- Added an API regression for masked/revealed linked indicators and audit behavior. Backend tests were not run because the fixture destructively rebuilds PostgreSQL schema and a verified isolated test database is unavailable. Browser walkthrough, responsive/keyboard interaction, named-role visibility, API execution, and UAT reconciliation remain unverified.

## Follow-up: indicator access verification (25 November 2026)

The standalone sidebar item is absent, but `/indicators` and `/indicators/{indicator_id}` remain implemented routes. Current workflows verified against the route, screen, API, service, model, and permission implementations:

| Activity | Where users perform it | Permission / limitation |
|---|---|---|
| Register a reusable indicator | Historical Intelligence > **Manage indicator records** > **Add identifier or indicator**. Incident Details can add-and-link; entity and victim profiles can check and add/link in context. | `indicator.create`; adding profile links also requires the existing entity/victim edit or create permission. |
| Link existing indicator to incident | Incident Details > Identifiers & connections > exact type/value lookup > link existing value. | `indicator.create`; exact typed lookup is protected. |
| Associate to person/organization | Entity profile > Linked identifiers and indicators > exact-match check; or indicator profile > Associate an existing profile. | `indicator.create` + `entity.edit`; duplicate links are rejected. |
| Associate to victim | Victim profile > Associated identifiers and indicators > exact-match check > Associate existing value. | `indicator.create` + `victim.create` or `victim.edit`; same type/HMAC record is reused. Values remain masked without `indicator.reveal`. |
| Search across historical incidents | Historical Intelligence > **Identifier or indicator** > type + exact value. | `indicator.search`; exact lookup only, not unrestricted encrypted-value search. |
| View associated incidents and profiles | Open indicator history from a Historical Intelligence result or linked indicator on incident/entity/victim detail. | Results include incident relationship sources, entity and victim profiles, and related indicators subject to existing permissions. |
| Update/deactivate indicator | Not available in the current application. | The model has no active/deactivated state and the API has no update/deactivate operation. A lifecycle and audit policy requires approval before implementation. |

### Runtime verification limits

- Started Vite locally and received HTTP 200 SPA-shell responses for `/intelligence`, `/indicators`, and `/indicators/test-id`. This verifies route fallback, not authenticated UI completion.
- The local backend OpenAPI endpoint responded. Unauthenticated requests to indicator detail, exact search, and create returned HTTP 401, confirming these APIs reject unauthenticated callers without modifying records.
- No authorized test session was available; the create/link/search/profile workflows were not completed in the running UI. Permission details above are source-verified, not role-runtime-verified. No database content was read or modified.
- Vite was stopped after route checks. Database-backed tests were not run because a verified isolated PostgreSQL database was unavailable.
## Increment 15 current-source correction (2026-11-30)

The coordination workflow now permits an EFM request creator to choose an active department when no effective Fraud Type ownership mapping exists. A valid ownership map supplies a primary/supporting recommendation; a route outside it (or a conflicting map) is treated as an exception requiring the existing assignment permission and a reason. Department User access remains scoped to actually assigned requests plus active membership; no general incident or Fraud Type-wide data access is inferred. Incident status review and fraud confirmation now reject the original registrant by user ID. Current implementation and test boundaries are recorded in `INCREMENT_15_IMPLEMENTATION_STATUS.md`; earlier findings above describe the source at the date of that assessment.
