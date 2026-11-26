# Business Value and KPI Framework

**Status:** proposed measurement framework, not evidence of realized benefits. Gather a baseline before a pilot; targets require EFM management approval.

## Measurement principles

Use synthetic data only for this prototype. A future controlled pilot must use an approved dataset and named data owner, period, denominator, privacy treatment and measurement method. Compare like-for-like work before and during the pilot. Report both medians and sample size; do not infer causation from a small uncontrolled pilot. Keep Clari5 monitoring metrics distinct from confirmed EFM-FIR incident outcomes.

| Candidate KPI | Definition | Baseline method | Proposed pilot target (approval required) |
|---|---|---|---|
| Manual report preparation time | Median staff minutes from approved source extract to reviewed management draft | Time at least 10 comparable reports before pilot | 20% lower median, with no increase in correction rate |
| Historical information retrieval time | Median minutes to find and verify source records for a defined question | Timed, scripted task with sample and participant count | 20% lower median |
| Analytical answer accuracy | Correct supported factual claims divided by all factual claims in a blind review set; separately record citation precision | Business reviewers score fixed questions against source of truth | At least 95% supported claims and 100% numeric/currency correctness; thresholds require approval |
| Coordination response turnaround | Median elapsed business hours from request assignment to first usable response | Baseline from approved task sample after workflow is persistent | Establish baseline first; proposed 10% improvement only if comparable workload and staffing |
| Requests completed on time | Requests closed by approved due date / all requests due in period | Persistent request and assignment timestamps; define pause/extension policy | At least 80%; target needs SLA and denominator approval |
| Management report preparation time | Median time from period selection to reviewer-approved report | Time a comparable manual reporting cycle | 15% lower median |
| User adoption | Eligible pilot users completing at least one approved task per month / eligible pilot users | Named pilot roster and privacy-approved usage telemetry | At least 70% monthly active use |
| User satisfaction | Average response to a consistent 1–5 usability survey with response count | Pre-pilot workflow survey | At least 4.0/5 with response rate reported |

These are candidate target values, not promised outcomes. Do not measure department performance from the current process-local requests; their sample is synthetic and non-representative.

## Business value hypotheses

- Faster historical retrieval may reduce manual search effort; verify through timed tasks.
- Source references and transparent calculations may reduce review effort and improve report traceability; verify reviewer correction rates.
- Persistent, authorized task coordination may improve follow-up visibility; this capability is not yet durable or operationally approved.
- Natural-language phrasing may make verified statistics easier to interpret; the current assistant is deterministic and bounded, not a production AI service.

## Governance for a pilot

EFM management approves use cases, targets and interpretation. Information Security/Data Privacy approves data class, retrieval scope and telemetry. IT approves hosting, model lifecycle and availability. Records owner approves retention. Measure only necessary metadata, avoid storing full prompts or sensitive response content, and publish limitations with every result.
