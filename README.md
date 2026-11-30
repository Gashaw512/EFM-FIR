# EFM-FIR

EFM-FIR is the Enterprise Fraud Management Division's internal registry for manually reported fraud incidents and related historical information. It complements the bank's existing Clari5 platform; it does not monitor or block transactions.

## Current status

The application includes incident registration and review, historical Excel/CSV import, searchable incident records, entity and victim profiles, indicator search, dashboards, CSV reports, user and reference-data administration, and audit history.

Phase 5 business acceptance scenarios and decisions awaiting EFM/records-owner approval are tracked in [UAT_TEST_PLAN.md](UAT_TEST_PLAN.md) and [BUSINESS_DECISIONS_FOR_ACCEPTANCE.md](BUSINESS_DECISIONS_FOR_ACCEPTANCE.md). Source usability changes are not business acceptance or production authorization.
The Phase 5.3 registrar-identity correction is source/build verified; backend lifecycle tests and dashboard/report reconciliation still require authorized isolated-database and named-role UAT execution.
The incomplete-import list query's correlated financial subquery has been corrected in source and an API regression case added; endpoint runtime verification remains pending because the isolated test PostgreSQL endpoint is unavailable.
The source-based module workflow review is in [PHASE_5_BUSINESS_REVIEW.md](PHASE_5_BUSINESS_REVIEW.md).
The broader source-verified end-to-end capability assessment, current workflow map, and approved-decision backlog are in [END_TO_END_BUSINESS_PROCESS_ASSESSMENT.md](END_TO_END_BUSINESS_PROCESS_ASSESSMENT.md). That assessment documents the earlier source snapshot; the persistent coordination work described below was added afterward. Operational acceptance remains pending.

**Current source update (30 November 2026):** migrations `0011`–`0014` add the persistent incident-linked departmental request lifecycle, role categories and department membership scope, and request/response attachments reusing the private evidence store. The dashboard and Reports & Analytics now include permission-scoped coordination workload counts and CSV reporting. This is source implementation, not database execution, named-role UAT, business approval, or production readiness; verify the actual environment before operational use. See [PHASE_STATUS.md](PHASE_STATUS.md) and [docs/PERSISTENT_DEPARTMENTAL_COORDINATION.md](docs/PERSISTENT_DEPARTMENTAL_COORDINATION.md).

**Production deployment is not approved.** Before live use, complete role/workflow decisions, security review, deployment controls, recovery planning, and business acceptance listed in [DEPLOYMENT_READINESS.md](DEPLOYMENT_READINESS.md). Use synthetic records until the bank authorizes live use.

## Local development

For Windows setup, PostgreSQL configuration, and local startup, follow [WINDOWS_SETUP.md](WINDOWS_SETUP.md) and [DATABASE_SETUP.md](DATABASE_SETUP.md). Do not expose the local development server to the bank network.

## Access model

FastAPI enforces permissions independently from frontend navigation. Current role grants are maintained in [permissions.py](backend/app/core/permissions.py):

| Role | Current scope |
|---|---|
| System Administrator | Redacted incident oversight, user/reference administration, and audit viewing |
| EFM Manager | Incident review, reports/exports, masked entity/victim information, entity review, and indicator search |
| EFM Supervisor | Incident edit/review, sensitive entity/victim access, and authorized intelligence management |
| EFM Officer | Incident registration/edit, entity and indicator management, and exact victim search/create |
| Read-Only EFM User | Incident/report viewing and masked entity information |

These are current grants, not a substitute for bank-approved job-role mapping. See deployment readiness for unresolved assignment, approval, and record-edit rules.

The detailed source-based role assessment, proposed target model, and staged implementation plan are in [ROLE_ACCESS_CONTROL_ASSESSMENT.md](ROLE_ACCESS_CONTROL_ASSESSMENT.md), [ROLE_ACCESS_CONTROL_DESIGN.md](ROLE_ACCESS_CONTROL_DESIGN.md), and [ROLE_ACCESS_CONTROL_IMPLEMENTATION_PLAN.md](ROLE_ACCESS_CONTROL_IMPLEMENTATION_PLAN.md). These documents are recommendations only; existing role grants remain unchanged pending approval.

## Verification

Automated backend tests require a dedicated PostgreSQL test database. The suite drops and recreates that database's `public` schema; never point it at a development, UAT, or production database containing records. See [DATABASE_SETUP.md](DATABASE_SETUP.md) and [UAT_TEST_PLAN.md](UAT_TEST_PLAN.md).

The previously reported backend baseline was 70 passing tests on an isolated PostgreSQL database. That is not a result for the current Phase 4 increment. Current verification is recorded in [PHASE_STATUS.md](PHASE_STATUS.md); backend integration tests require an explicitly verified isolated PostgreSQL test target, and this phase does not access any database. A successful frontend build is not production sign-off. See [UAT_TEST_PLAN.md](UAT_TEST_PLAN.md) for scenarios that still require role-based business acceptance.

## Deployment

Deployment requirements and outstanding controls are in [DEPLOYMENT_READINESS.md](DEPLOYMENT_READINESS.md). No deployment or live-data use is authorized by this repository documentation.
### Current coordination workflow status

The latest operational workflow and verification details are in [Increment 15 implementation status](INCREMENT_15_IMPLEMENTATION_STATUS.md). In particular, Fraud Type ownership guides routing but is not required to create a request; current user/department access continues to be scoped by the actual request assignment and active department membership. Earlier assessment notes remain historical where marked as such.

Department administration now displays primary/supporting Fraud Incident Types from the existing effective-dated ownership records and opens the same ownership editor available from Fraud Incident Types. The Department User selector API now includes the active flag consumed by the UI. Increment 16 unit/build checks passed, but PostgreSQL integration, authenticated browser testing, named-role UAT, and deployment readiness remain unverified; see PHASE_STATUS.md and UAT_TEST_PLAN.md.
