# EFM-FIR

EFM-FIR is the Enterprise Fraud Management Division's internal registry for manually reported fraud incidents and related historical information. It complements the bank's existing Clari5 platform; it does not monitor or block transactions.

## Current status

The application includes incident registration and review, historical Excel/CSV import, searchable incident records, entity and victim profiles, indicator search, dashboards, CSV reports, user and reference-data administration, and audit history.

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

## Verification

Automated backend tests require a dedicated PostgreSQL test database. The suite drops and recreates that database's `public` schema; never point it at a development, UAT, or production database containing records. See [DATABASE_SETUP.md](DATABASE_SETUP.md) and [UAT_TEST_PLAN.md](UAT_TEST_PLAN.md).

The latest previously completed backend run passed 70 tests on an isolated PostgreSQL database. The focused victim-link tests added in the current work increment have not run because the isolated PostgreSQL test endpoint was unreachable. TypeScript checking passes; the latest production bundle build could not be completed because Vite/esbuild subprocess creation was blocked. This is not a production build sign-off. See [PHASE_STATUS.md](PHASE_STATUS.md) and [UAT_TEST_PLAN.md](UAT_TEST_PLAN.md) for the current verification boundary.

## Deployment

Deployment requirements and outstanding controls are in [DEPLOYMENT_READINESS.md](DEPLOYMENT_READINESS.md). No deployment or live-data use is authorized by this repository documentation.
