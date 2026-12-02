# EFM-FIR Email Delivery Configuration

Email settings are available to authorized administrators under **Administration → Notifications → Email Settings** (`system.health.manage`). They configure an SMTP or approved Exchange relay for explicit administrator testing. Business workflow email is not active: no incident, account, or coordination event hooks or approved recipient rules are connected.

## Stored settings and credentials

Sender identity, SMTP hostname and port, TLS mode, authentication choice, username, and enablement are stored in the existing `system_settings` table. No schema migration is needed. Passwords and OAuth2 access tokens are not accepted by the API or browser, and are never written to `SystemSetting` or audit records.

Provide only the credential selected by the administrator through the protected FastAPI service environment:

- `SMTP_PASSWORD` for the basic SMTP authentication mode, or
- `SMTP_OAUTH_ACCESS_TOKEN` for the OAuth2 XOAUTH2 mode.
- `SMTP_TIMEOUT_SECONDS` optionally sets the bounded connection timeout (2–30 seconds; default 8).

Restart FastAPI after changing an environment secret. Do not put actual values in `.env.example`, source control, browser storage, or logs. A status response reports only whether a credential is present.

## TLS and Microsoft mail

TLS is mandatory: select STARTTLS or implicit TLS/SMTPS. Certificate validation uses the host's normal trusted CA configuration. Basic SMTP authentication is offered as a transport capability; this does **not** mean Microsoft 365 SMTP AUTH is enabled for Wegagen. Microsoft 365 may require an approved Exchange relay or OAuth2. The current OAuth2 mode consumes a deployment-provided access token and does not issue or refresh tokens itself. Token issuance, scope, rotation, and secret delivery must be provided through an approved bank identity and secret-management process before use.

## Information required from Bank IT / Microsoft 365 administrators

Obtain and approve:

1. SMTP hostname or Exchange relay address.
2. Port and TLS mode (STARTTLS or implicit TLS).
3. Whether the application host is allowed to reach the mail endpoint through network controls.
4. Approved authentication method: unauthenticated internal relay, SMTP AUTH password, or OAuth2.
5. Service mailbox/user identity and allowed sender address.
6. Whether SMTP AUTH is enabled for that mailbox/tenant, or whether an OAuth2 client/token process or Exchange relay is required.
7. Any sender restrictions, relay allowlisting, and certificate-chain requirements.

Do not use a real endpoint until the mail administrator and application owner approve it. The **Test connection** action opens a TLS connection and authenticates, if configured. **Send test email** is a separate explicit action to a recipient entered by the administrator; its short message contains no incident or customer data. Both actions are audited. Failure messages omit server exceptions and credentials.

## Operational Intelligence

The global chat uses `POST /api/intelligence/query` for operational analytical questions. It calls existing dashboard and permission-scoped coordination services through the current application session. It does not execute model-generated SQL, send operational records to Ollama, or fall back to synthetic results. The operational source is disabled until an administrator successfully tests its database connectivity and then enables it. Isolated demo mode continues to block this operational endpoint; the synthetic workspace remains separately labelled and available only under its existing deployment restrictions.

The source panel lists supported business domains and capabilities. These describe the typed application-service contract; they are not a claimed database table allowlist. Schema and SQL are not administrator-configurable. Current support is limited to the explicit deterministic intents implemented in the backend. A database/browser integration test was not performed for this code change; do not consider operational data access or email delivery production-approved on the basis of unit tests alone.
