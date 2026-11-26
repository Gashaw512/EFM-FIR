# Authenticated Testing Guide

## Purpose and safety boundary

Use this guide only in a local development environment with synthetic data. Do not create or alter production/UAT users, connect to banking data, bypass JWT/RBAC, or use real credentials. The prototype retains the existing authentication architecture; tests must exercise it rather than replacing it.

## Current verified state

- Focused API tests authenticate requests through test-only dependency overrides and verify permission denials. They do not prove browser login, token issuance, session persistence, or a complete authenticated user journey.
- A local route-shell request returned HTTP 200 and anonymous access to a protected analytics API returned HTTP 401 during Phase D smoke checks.
- No approved interactive synthetic accounts or browser automation setup are currently available.
- The normal backend test fixture rebuilds the PostgreSQL `public` schema. It must not run until `TEST_DATABASE_URL` has been independently verified as a disposable isolated test database.

## Safe preparation for an interactive walkthrough

1. Use a separate local checkout and environment. Copy no `.env` file or secret from UAT/production.
2. Create a new disposable PostgreSQL database on an isolated local PostgreSQL instance. Confirm its host, database name, owner, and lack of valuable data independently before using tests. Do not rely on a `_test` suffix as proof.
3. Configure `TEST_DATABASE_URL` only for the test shell after verification. Review `backend/tests/conftest.py` first because it drops and recreates `public`.
4. Run migrations and seed only the disposable database using the repository's supported local scripts. Use synthetic fixture users and synthetic records only. Never paste fixture passwords into documentation, tickets, or shared chat.
5. Verify the synthetic users' roles from the local fixture. Do not expand the role matrix to make a walkthrough work.
6. Start the backend and frontend using [Local Setup and Run Guide](LOCAL_SETUP_AND_RUN_GUIDE.md). Keep Ollama disabled unless separately approved and installed locally.
7. Sign in through the normal UI. Capture the displayed user/role and verify a direct anonymous API request remains denied.
8. Walk through analytics, report import/export, coordination transitions, report generation and audit viewing. Confirm denied operations with each role, especially Read-Only and a creator attempting to review their own request.
9. Test responsive sizes with browser developer tools or an approved test runner. Record browser/version, viewport, role and result.
10. Dispose of the isolated database only after confirming its exact target and following local test cleanup procedures. Never point cleanup at shared development, UAT or production.

## Suggested role walkthrough

Use only the role fixtures the repository already defines: System Administrator, EFM Manager, EFM Supervisor, EFM Officer and Read-Only EFM User. Existing grant behavior is documented in `backend/app/core/permissions.py`; this prototype does not add permissions. Verify actual access against that file and API dependencies rather than assuming a role's name implies access.

Exercise at minimum: unauthenticated request; missing `report.view`; report-view access; incident-view access; officer-created request; same-user checker denial; second authorized checker; user without `incident.review`; and audit visibility. Preserve and report the fact that EFM Supervisor currently combines edit and review permission in the existing matrix.

## Reporting results

For each scenario record: test account role (not password), browser/viewport, endpoint or page, expected result, observed result, timestamp, and whether data was synthetic. Redact tokens, identifiers and personal data. Do not call a dependency-override API test an authenticated browser test.
