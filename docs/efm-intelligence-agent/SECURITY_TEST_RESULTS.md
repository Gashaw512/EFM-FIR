# Security Test Results — Phase C.1

**Environment:** isolated Python venv; test app with auth and database dependencies overridden. No actual application DB, real credentials, customer information, or Clari5 data.

| Control / case | Actual result |
|---|---|
| Request without authentication | Query and sample-download requests returned HTTP 401. |
| Authenticated user without required permission | Query and upload returned HTTP 403 before parser/audit work. A user with only `indicator.search` was denied. |
| Retrieval permissions | `incident.view` permitted synthetic retrieval. Oversight-only output suppressed record-level citations. |
| Report permissions | `report.view` permitted imports and sample download; `incident.view` alone was denied. |
| Invalid CSV structure | Rejected with HTTP 422; header mismatch details do not echo cell contents. |
| Invalid XLSX bytes | Rejected with HTTP 422 and a generic safe message. |
| Oversized upload | 1,000,001-byte input rejected with HTTP 422; service maximum is 1,000,000 bytes. |
| Unexpected columns | Exact header/order validation rejects the workbook instead of dropping columns. |
| Malformed data | Row-level date, enum, count and amount problems are represented as rejection reasons; they do not cause an unhandled exception. |
| Synthetic validation | Only the three fixed alert references and exact approved synthetic row values are accepted. A synthetic flag alone is insufficient. Duplicate references are rejected. |
| Sensitive-like value | A synthetic secret sentinel placed in an amount cell was not echoed in the response or audit record. Response contains the source row number/reference and validation reason only. |
| Audit | Query/import produces existing audit model entries containing action/source and row counts. Question text, file name, row cells, and file bytes are not persisted. |
| Incident write isolation | The mocked persistence adapter observed audit entries only; the prototype route does not call incident APIs/services or add incident models. |
| Arbitrary command/model/network use | No model client, subprocess, shell, SQL-generation path, or external API call exists in the feature. |

**Execution:** 13 focused tests passed. This is not a penetration test, live deployment check, or database test. The test app used a fake database; actual audit persistence remains to verify in a disposable integration environment.

## Security observations for local AI

- Ollama's local API does not require authentication. Keep it bound to `127.0.0.1:11434`; do not expose it to the LAN or Internet. The EFM-FIR backend must be the only application client, and the model service must receive an authorized minimal evidence package, never DB credentials or direct SQL access.
- Explicitly disable Ollama cloud features for offline evaluation and avoid model names/tags that route to cloud.
- Treat retrieved documents, source rows, and prompts as untrusted data. No tool execution, browser, filesystem or database tools; encode source excerpts as data; limit input/output and time; validate citations against server-side retrieved references.
- Prompt injection resistance was **not tested** because no model was available. A deterministic parser has no LLM prompt-injection surface, but that does not validate future model behavior.
