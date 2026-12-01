# EFM Intelligence Demonstration Guide

## Before the demonstration

Start the existing backend and frontend as described in [Local Setup and Run](LOCAL_SETUP_AND_RUN_GUIDE.md), sign in with an existing authorized development account, and open **EFM Intelligence**. A role with `incident.view` can use the synthetic assistant and analytics; `report.view` is required for management reports/import; `incident.edit` is required to create/respond; `incident.review` is required for review, closure, reassignment, reset and escalation drafts. These are existing prototype permission codes, not a proposed production role grant.

## 10–15 minute walkthrough

1. Open **Assistant**. Ask “How many confirmed fraud incidents were registered during the last six months?” Review the reporting period, method note, source and synthetic incident references. Use Copy answer.
2. Ask for the most frequent categories, regions or methods. Explain that these are counts from fixed synthetic records and do not prove a pattern or causation.
3. Ask to compare the current and previous quarter. Review both periods and counts.
4. Open **Fraud analytics**. Adjust dates and category, region or department. Review monthly counts, category/region/department charts, currency-separated exposure, and source references.
5. Open **Management reports** (where permitted). Choose report type and filters, generate a preview, download Excel or use browser Print / Save as PDF. Discuss verified figures separately from human-review recommendations.
6. Open **Report import**. Download the sample CSV or Excel, import it, and inspect accepted/rejected counts, source rows, monitoring totals, and the cross-source comparison. Explain that Clari5-style monitoring rows are not confirmed EFM fraud incidents.
7. Open **Coordination** (where incident view/edit access permits). Review seeded synthetic requests. Create a request against a `SYN-EFM-*` record, submit it, start work, submit a synthetic response, request clarification or review it, and close only after review. A supervisor/manager permission can reassign and prepare an escalation draft. Verify the incident status is unchanged.
8. Show request history and the audit trail. Reset only the synthetic request fixture if a repeat demonstration is needed.

## Safe demonstration rules

Use synthetic fixture references only. Do not paste real customer, account, employee or incident information into the assistant, forms, or uploaded report. The sample importer accepts only the documented synthetic marker/schema. No live Clari5 connection or automatic communication exists.
