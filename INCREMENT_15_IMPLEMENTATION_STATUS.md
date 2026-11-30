# Increment 15 — Current Source and Verification Status

**Baseline:** `feature/efm-intelligence-platform-foundation` at `1f288d93ccfe5cb5dd305aa168ce9556e61a652a` (same as fetched `origin/feature/efm-intelligence-platform-foundation` at inspection). This is an implementation status record, not a business approval or UAT acceptance.

## Implemented in source

- Incident status changes now reject review/approval-like transitions by the immutable user ID that registered the incident. Fraud confirmation/reversal also rejects the registrant. Existing transition rules, permission checks, audit/history behavior, and role grants are retained.
- Fraud Type ownership remains a routing recommendation. A configured active primary/supporting department is shown for a new request. When no current mapping exists, an EFM requester with the existing request-create permission can choose any active receiving department; the missing map is not a blocker. A route outside a clean configured mapping, or a route while conflicting legacy maps need review, requires the existing request-assignment permission and a reason. No permission grant was added. The chosen current mapping is evaluated for the request date, not the incident's historical date.
- Department Users remain limited to requests assigned to an active department with current membership. This does not grant visibility to every incident of a Fraud Type. They receive the minimum request-linked incident reference/context already provided by the request projection, not general incident or profile access.
- The existing coordination queue shows last activity and supports a user-selected outstanding due-through date, allowing staff to examine approaching deadlines without an invented threshold. A permission-scoped summary is available to the existing Dashboard, and the existing Reports & Analytics page can export a coordination summary CSV. Request counts and distinct linked incident counts are separate; overdue work derives from recorded due dates. Turnaround values are observed calendar-day averages, not an SLA or performance rating.
- Existing persistent responses, reviews, assignment history, amendments, attachment/evidence storage, quarantine and clean-only download behavior are reused. No new schema or migration was introduced.

## Verification performed

- Focused database-independent coordination/incident suite: **44 passed, 0 failed**; one Starlette TestClient/httpx deprecation warning. The full safe unit suite: **201 passed, 0 failed**, with one Starlette deprecation warning. An initial sandbox run had 6 evidence-storage failures caused by private-directory ACLs; the same suite passed outside the sandbox. Both final runs used `--confcutdir=tests/unit`; the destructive root fixture was not loaded.
- Python compilation, TypeScript plus Vite production build, Alembic source history/head (`0014`), and `git diff --check` passed. The initial sandbox Vite build failed with `spawn EPERM`; the approved local execution completed successfully.
- Branch/head and fetched origin tracking ref were checked and matched at baseline. No migration was applied. No database was connected to.

## Not established

- PostgreSQL execution/schema validation, assignment race behavior under concurrent transactions, authenticated browser/device workflows, actual account/role behavior, production-grade scanner availability, and named-role UAT were not established by these database-independent tests.
- Existing permission templates were not changed. Use of `coordination.request.assign` as authority for routing outside a configured/conflicting owner mapping is an implementation using an existing permission; EFM/IAM approval of that policy is still required.
- Department-level access remains request-assignment and active-membership based. Visibility of all incidents by Fraud Type would be a separate sensitive access rule and is not granted here.
- Application audit events are append-oriented through workflows, but database-enforced tamper resistance was not verified or added.

## Decisions still requiring approval

1. Confirm the existing assignment permission is the correct authority for routing outside a configured owner mapping.
2. Confirm whether a Department User should see only the incident reference and minimum request context or an explicitly approved additional incident projection; no general incident access was added.
3. Approve any SLA thresholds, calendar/business-hour rules, reminders, or escalation triggers before automation; current behavior uses explicit due dates only.
4. Approve database-level audit integrity controls and scanner operational configuration before production use.
