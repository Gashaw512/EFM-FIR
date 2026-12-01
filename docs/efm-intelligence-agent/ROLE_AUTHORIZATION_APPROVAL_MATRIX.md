# Role and Authorization Approval Matrix

**Status:** proposed for approval. This is not a permission change or grant.  
**Existing roles:** System Administrator, EFM Manager, EFM Supervisor, EFM Officer, Read-Only EFM User.

## 1. Source-backed current baseline

Current role permission grants are defined in `backend/app/core/permissions.py` and enforced through backend dependencies. Department membership is not represented in the inspected user authorization model. Existing `incident.view` is not by itself a field-level masking promise. No AI or ticket permissions listed below currently exist unless explicitly stated as current.

| Role | Current relevant access verified in source |
|---|---|
| System Administrator | Redacted incident oversight, user/reference administration, audit view and system health. Not automatically granted ordinary incident view or sensitive victim/entity access. |
| EFM Manager | Incident view/review, reports/export, masked entity/victim view and review, indicator search. |
| EFM Supervisor | Incident view/edit/review; entity and victim view/sensitive/create/edit/review; indicator search/create/reveal. |
| EFM Officer | Incident view/create/edit; entity view/sensitive/create/edit; victim search/create; indicator search/create. |
| Read-Only EFM User | Incident view, reports, masked entity view. No listed write grants. |

The above is an implementation snapshot, not proof of deployed database grants and not a recommendation to broaden access.

## 2. Proposed decision matrix

Legend: **N** = no access by default; **R** = read only when separately authorized and scoped; **P** = may prepare/perform only if the named permission and scope are approved; **—** = not applicable. All proposed permissions require EFM and Information Security review. No role gains membership in a department by implication.

| Existing role | Query confirmed incidents with AI | Query approved policy | Create AI draft | View coordination requests | Create request | Assign/reassign | Respond | Review/clarify | Close request | View sensitive customer/evidence |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| System Administrator | N | N unless approved operational need | N | N by default | N | N | N | N | N | N; technical administration is not data authorization |
| EFM Manager | R within approved management scope | R by document ACL | P, unapproved draft | R within approved EFM oversight | P only if delegated | P only if explicitly delegated | Only if assigned and approved | P for independent designated review | P only with explicit authority/checker | Minimum fields for approved purpose |
| EFM Supervisor | R within assigned EFM scope | R by document ACL | P, unapproved draft | R within EFM scope | P within approved scope | P within approved EFM scope | Only if assigned and approved | P for work not created/owned by self | P only if policy grants and independent | Existing grants do not imply every incident/field |
| EFM Officer | R for specifically authorized records | R only for approved documents | P for own authorized work | R for assigned/owned requests | P if approved | N by default; assignment only if policy grants | P for assigned request | N for own-created/owned request | N by default | Minimum fields necessary for assigned work |
| Read-Only EFM User | N or approved masked aggregate only | R for general approved documents | N by default | Masked aggregate only if approved | N | N | N | N | N | Masked/default deny |

This matrix is deliberately conservative and incomplete where policy is unknown. Management must decide whether the Manager and Supervisor responsibilities are separate in practice and identify who independently reviews/closes work. The same human holding multiple roles must not bypass maker-checker; checks must compare person identity, not only role names.

## 3. Proposed permission catalog (not implemented)

Potential narrow permissions, subject to naming review:

- `ai.incident.query`
- `ai.knowledge.query`
- `ai.draft.create`
- `coordination.ticket.view`
- `coordination.ticket.create`
- `coordination.ticket.assign`
- `coordination.ticket.respond`
- `coordination.ticket.review`
- `coordination.ticket.close`
- `intelligence.trend.view`

Do not grant one umbrella `ai.admin` or `ticket.admin` permission to business roles. User/role administration remains distinct from incident/ticket authority. A technical administrator should not gain sensitive records by virtue of managing the host or users.

## 4. Required authorization model

1. Reuse current JWT validation, active-user checks and server permission resolution.
2. Check capability permission before any retrieval or side effect.
3. Apply row/object scope before database retrieval; apply field and document ACLs before content enters a model prompt.
4. Reauthorize citation opening, evidence download, report drill-down and every ticket response/transition.
5. Use effective-dated department membership from an authoritative source if approved; deny when membership is unknown, expired or unavailable.
6. Restrict a departmental responder to assigned tickets or explicitly approved departmental scope; do not grant all-incident access.
7. Apply creator/assignee/reviewer/closer conflict rules using user identity across all roles.
8. Keep system administrator technical permissions separate from business investigation access.
9. Log sensitive retrieval and denied access with minimum necessary metadata; define a protected audit channel and retention.

## 5. Decisions required for sign-off

For each role, approve/decline each capability and specify record scope, sensitive fields, export, time-bound grants, department scope, and conflict constraints. Name the accountable policy owner. This table is not an approval artifact until signed or entered into the bank's controlled decision system.

| Approval | Owner | Status |
|---|---|---|
| Role-to-AI capability grants and confirmed-record scope | EFM management + Information Security | Pending |
| Sensitive fields allowed in AI context and responses | Data owner + Information Security + Privacy as applicable | Pending |
| Department membership source and ticket visibility rules | IAM/HR data owner + EFM + Information Security | Pending |
| Request creator/assignee/reviewer/closer segregation | EFM management | Pending |
| System administrator access and break-glass exceptions | IT security + Information Security | Pending |
| Read-only summaries and small-group leakage controls | EFM + Information Security | Pending |
| Audit access and independent oversight | Information Security / Audit owner / Records owner | Pending |
