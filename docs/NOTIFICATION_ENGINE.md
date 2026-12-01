# Persistent notification engine

## Current scope

The notification outbox is introduced by forward-only Alembic revision `0016` (parent `0015`). It stores event metadata and one delivery row per resolved user/email. It does not yet connect incident, account, or coordination actions to notification events; no automatic business notifications are active until a later integration module adds explicit event hooks and approved recipient resolvers.

## Event and delivery lifecycle

Trusted backend workflows call `app.services.notifications.enqueue_notification` with an allowlisted event type, a stable idempotency key, a recipient resolver, and a small approved context. The resolver is responsible for selecting users through that workflow's authorized relationships. The service accepts user IDs, checks that recipients are active and have an email, and does not accept client-supplied recipient addresses. Event and delivery inserts plus the event audit entry are part of the caller's transaction; callers commit the business action and outbox together. The service never commits the caller's transaction and never calls SMTP.

Events progress through `pending`, `processing`, `complete`, or `failed`. Delivery rows progress through `pending`, `processing`, `sent`, `failed`, or `skipped`. The database uniquely constrains each event idempotency key and the event/recipient pair. Context fields are allowlisted and contain no narrative, customer/victim/account data, evidence, raw prompt, or financial details. Email messages are generated as bounded plain text from this context; editable templates are not implemented.

## Processing, retry and delivery guarantees

The optional FastAPI lifespan worker uses the existing application database session factory and TLS email transport. It is disabled by default (`NOTIFICATION_WORKER_ENABLED=false`) and also disabled whenever the synthetic demo profile is active. Once enabled after migration and approved email setup, each worker claims records using PostgreSQL `FOR UPDATE SKIP LOCKED`, commits the claim before sending, and performs one message at a time. Claim leases allow recovery after a process restart. SMTP has the existing bounded timeout.

Temporary errors receive exponential retry delays capped at one day and the configured maximum attempt count. Invalid/rejected recipients become non-retryable. Administrators with the existing `system.health.manage` permission can inspect safe delivery metadata and queue an eligible retry through `/api/notifications/deliveries`. Attempts, outcomes, and manual retries are audit-recorded without message bodies or credentials. This existing permission is reused for compatibility; a dedicated notification permission should be reviewed before broader administration is delegated.

SMTP cannot provide exactly-once delivery. If the mail server accepts a message and the worker stops before recording `sent`, a lease recovery may resend it. The implementation therefore provides durable queueing and bounded at-least-once attempts, not exactly-once delivery. The event/recipient uniqueness constraint prevents duplicate queue rows, not this SMTP acknowledgement ambiguity.

## Deployment prerequisites and limitations

1. Review and apply migration `0016` through the authorized deployment procedure; this task did not apply it.
2. Obtain the approved SMTP/Exchange hostname, port, TLS mode, sender, authentication approach, and server-managed secret from bank IT. No real mail configuration is included here.
3. Keep `NOTIFICATION_WORKER_ENABLED=false` until the migration and mail transport have been verified in the target environment. Enable only in a deployment that uses PostgreSQL and shares the same database.
4. Add workflow-specific resolver functions and call the enqueue service within the existing business transaction. Do not configure recipients by arbitrary email address or broadcast to all department members.
5. Rules, editable templates, recipient policies, business event hooks, and scheduled due-date notifications remain future work. No automatic notifications are claimed as operational.

The worker uses the shared application DB role and email settings. No separate database, queue broker, or SMTP credential store is introduced.
