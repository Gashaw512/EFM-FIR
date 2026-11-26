# Security Implementation Notes

- Every endpoint uses the existing JWT `get_auth_context` dependency and current permission catalog. Frontend tab visibility is supplementary only.
- Existing permission codes are reused: `incident.view`, `incident.oversight.view`, `incident.edit`, `incident.review`, and `report.view`. No role definition or user assignment changed. Aggregate-only oversight omits record references.
- Clari5 report files are still restricted to `report.view`, size-limited, schema-validated, synthetic-marker-validated, processed in memory, not persisted, and never create/change incident records.
- The new analytics operate only on source-defined synthetic fixture rows. Parameters are validated by FastAPI and service filters; no generated SQL.
- Audit entries contain actor, action, synthetic record reference and minimal generic detail. User prompts, response bodies, report content and free-text coordination responses are not copied to audit details.
- The optional model is disabled by default and server-side only. Only `http://localhost` or loopback IP hosts are permitted. Requests have timeout/output limits and only deterministic evidence is included. No public AI API is configured.
- Coordination records are synthetic, process-local, bounded by fixed departments/references and audited for actions. This storage is reset on restart, not durable, and unsuitable for multiple workers or production. Do not treat it as an approved department access model.
- No schema changes, new DB tables, secrets, live data, external integrations or production access were introduced.

Remaining security work before any controlled-bank use: dedicated coordination permissions and department/resource-level authorization; durable DB persistence and transaction/audit semantics; CSRF/rate/abuse review; concurrency and worker design; model artifact validation and isolation; retention/backup; penetration, privacy and Information Security review; authenticated browser testing; formal business and change approvals.
