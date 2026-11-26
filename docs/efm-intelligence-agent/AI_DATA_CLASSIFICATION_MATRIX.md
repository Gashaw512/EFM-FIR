# AI Data Classification and Handling Matrix

**Status:** proposed minimum handling controls. The bank's approved classification policy takes precedence. No real data is approved for the pilot.

## 1. Pilot boundary

**Synthetic data exclusively.** Use purpose-built synthetic incidents, entities, victims, indicators, users, ticket requests and policy-style documents. Do not copy, transform, mask, hash, sample or export production/UAT records into the pilot. Synthetic datasets must not contain real customer or employee information or production identifiers.

## 2. Data matrix

| Data class / example | Proposed pilot use | Model context | Retrieval/index | Logs/audit | Retention / control |
|---|---|---|---|---|---|
| Public, approved reference material | Not required for minimum pilot; only if owner/license approves | May be included with source citation | Index only after rights/provenance check | Source ID/version only | Owner-defined; license and withdrawal process |
| Synthetic incident facts | Allowed; clearly labeled synthetic | Yes, minimum fields for test question | Synthetic-only isolated store/index | Actor, query class, synthetic source IDs, outcome | Delete at pilot end under approved test cleanup; retain aggregate test evidence only |
| Synthetic policy/procedure sample | Allowed only as a fabricated test document, not a bank instruction | Yes, scoped excerpts | Synthetic corpus with test ACL | Document/version/chunk IDs; avoid full text | Test corpus removed at pilot close; keep source-free test results |
| Real incident narratives, status, assigned staff, investigations | Prohibited in pilot | Excluded | Excluded | No copies in traces/logs | Any later use requires separate data-owner and security approval |
| Confirmed fraud flag/status | Synthetic flag only for test cases | Only within approved synthetic use case | Synthetic fixture | Store fixture/source ID and expected semantics | Production semantics and imported-record treatment pending EFM decision |
| Customer/victim name, customer ref, account, phone, email | Prohibited in pilot | Excluded | Excluded from embedding and retrieval by default in any future design | Never log values; synthetic placeholders only | Future access requires explicit purpose, field grant, minimization and retention approval |
| Suspected person/organization and incident-specific allegation | Synthetic only | Excluded from pilot unless needed in a reviewed test; then fictional and minimized | No real identity index | No real names or evidence | Association is not wrongdoing; retain review status/context if future use approved |
| Indicators (accounts/cards/phones/devices/transaction references) | Synthetic only | Excluded from pilot | No production values or HMAC indexes | No raw values | Future design must preserve existing encryption/HMAC protections and exact permission boundary |
| Ticket request/response, employee remarks and escalation | Tabletop/synthetic only | No live content in pilot | No production ticket index | Synthetic actor IDs only | Retention, employment data treatment and access need approval |
| Evidence files, source workbooks, emails, attachments | No real files. Use synthetic fixtures only if parser security is tested in an isolated harness. | No production evidence | No production attachment ingestion | Never log file contents | Malware scanning, storage ACL, legal hold and deletion policy required before future use |
| Credentials, JWT/encryption/HMAC keys, service tokens, system prompts | Never eligible | Prohibited | Prohibited | Never log | Secret manager and separate privileged handling; incident response if exposed |
| Model requests/responses and embeddings | Synthetic test only | Synthetic content only | Isolated, disposable index | Metadata-first; raw text disabled | Exact retention and deletion propagation must be approved before operational use |
| Operational metrics and resource data | Pilot host performance only, no unrelated host details | Not sent to model | Not indexed | Aggregate resource/time/error measures | Use scoped monitoring; do not expose unrelated system logs |

## 3. Proposed future classification controls

- Bind every source to owner, classification, effective date, version, approved status, retention rule and permission policy before indexing.
- Derive chunk/index ACL from the source document. Revoke/delete access across source, index, cache, replicas and backups according to approved policy.
- Treat embeddings as sensitive derivatives; they are not declassified merely because source text is absent.
- Exclude personal identifiers and evidence from embedding by default. Any exception requires data-owner approval, specific role authorization and documented purpose.
- Apply user/object/field permissions before model context creation and again before citation delivery.
- Use no shared answer cache across users unless the cache key includes authorization scope and all sources are reauthorized.
- Do not record full prompts/responses by default. If business audit requires them, obtain privacy/legal/records approval and implement redaction, access controls, retention and deletion.
- Never transmit bank-confidential data to public model endpoints or allow model-runtime egress unless separately approved for an explicitly bounded purpose.

## 4. Pilot data authorization checklist

- [ ] EFM confirms the test records are fully synthetic and non-identifying.
- [ ] Data/test owner approves the fixture and confirms no production export was used.
- [ ] IT confirms isolation from production database and credentials.
- [ ] Information Security confirms network egress/bind controls and artifact handling.
- [ ] Document owner approves the synthetic document and test citation metadata.
- [ ] Test lead verifies cleanup, log content and audit artifact handling.
- [ ] Any accidental real-data appearance stops the test and follows the bank's incident procedure.
