# Phase E Known Limitations

## Verified scope

- The feature is a synthetic demonstration on `prototype/efm-intelligence-synthetic`; it is not merged, deployed, bank-approved or production-ready.
- Analytics use a fixed synthetic confirmed-incident fixture. Geographic, department and method attributes are illustrative. No live EFM database retrieval occurs.
- The Clari5 report path accepts the project's synthetic sample format only. There is no live Clari5 API, database, browser automation or scheduled-export integration.
- Optional Ollama summarization code exists, disabled by default. No Ollama runtime/model was installed or evaluated in the current environment.
- Coordination requests are held in process memory, reset after restart, and are not consistent across multiple workers. They have no real employee assignment, department membership, document repository or SLA policy.
- Existing five-role permissions are reused for synthetic actions. No new production permissions were granted and there is no department-scoped authorization.
- Audit actions are written through the existing audit service in the application path. A database integration and immutable-storage validation were not performed in this phase.
- Report Excel export is available; PDF uses browser print/save. It is not an approved official Bank report template.

## Not verified

- Authenticated end-to-end browser workflow and role-specific pages using approved synthetic accounts.
- Responsive behavior in real browser viewports and assistive technology.
- Database integration, restart persistence, concurrent coordination behavior and backup/restore.
- Full backend suite that loads the schema-dropping fixture.
- Local-model factuality, numerical preservation, source citation, prompt injection, leakage, latency, resource use, English or Amharic performance.
- Operational controls, deployment packaging, monitoring, incident response and production retention.

## Required before any controlled pilot

Obtain business approval for workflow and report definitions; IAM/Security approval for data scope and department access; records/privacy approval for retention and source handling; IT approval for host, backups and optional inference runtime; and a verified isolated test environment. Design and test durable coordination before relying on it for bank responsibilities. Maintain deterministic calculations and human review as controls.
