# 15-Minute EFM Intelligence Demonstration

**Environment:** local synthetic demonstration only. Start from the documented local setup. Confirm the banner reads “DEMONSTRATION ENVIRONMENT” and the source badge says synthetic/deterministic. Do not use UAT/production users or data.

| Time | Demonstration | Expected result |
|---|---|---|
| 0:00–1:00 | Open EFM Intelligence and explain scope | One workspace; no live Clari5 or production records. The model is optional and may be unavailable. |
| 1:00–2:30 | Ask “How many confirmed fraud incidents were registered during the last six months?” | Bounded deterministic answer, generated time, reporting period, calculation, synthetic source and record references. |
| 2:30–3:30 | Ask for most frequent categories | Current fixture result: Digital 8, Card 7, Payment 7 over the complete 22-record fixture; cite synthetic incident refs. |
| 3:30–5:00 | Compare current and prior quarters | Current quarter 6 and prior quarter 6 for the fixture and dates in the implementation; the endpoint reports actual date windows. |
| 5:00–6:00 | Open Fraud analytics and review financial exposure | Separate currency totals: ETB 1,324,000.00; EUR 125.00; USD 1,090.00. Explain no currency conversion. |
| 6:00–7:30 | Generate an executive summary, then a coordination performance report | Report preview is deterministic and source-labelled. Coordination preview shows request statuses/due dates, distinct from incident status. |
| 7:30–9:00 | Download sample CSV and Excel, then import one synthetic sample | Accepted/rejected rows and currency-specific monitoring aggregates appear. A monitoring row remains an alert/report fact, never a confirmed fraud incident. |
| 9:00–12:00 | Create a departmental request linked to a synthetic incident; submit it; open history | Request uses `SYN-EFM-*` only. Show its process-local status history. Another authorized checker can review; creator cannot review/return/close their own request. |
| 12:00–13:30 | Prepare an overdue escalation draft if the seeded request is still overdue | Draft only; it is not sent and does not automatically reassign or close anything. Seed due dates are relative to local date. |
| 13:30–15:00 | Review audit trail for demonstration events and close | Audit metadata records actions, not free-text response bodies. Reiterate persistence and authenticated browser tests remain outstanding. |

## Conditions and honest presentation

Expected numerical values above describe only the committed synthetic fixture, except quarter comparisons which depend on the run date and fixture dates; read the returned date interval aloud. The seeded coordination request due date is created relative to the backend date. Do not promise real department performance, risk detection, causal patterns, confirmed Clari5 results, or production readiness. Do not claim model-generated answers when the UI reports deterministic mode.

If the local UI requires a database-backed login and no isolated synthetic account is available, do not bypass authentication. Demonstrate the backend test report and stop the browser walkthrough at that gate.
