# Deployment Guide — EFM Intelligence Agent

**Status:** Target deployment guidance; no AI deployment exists or is authorized.

## 1. Environment separation

| Environment | Purpose | Data | Approval |
|---|---|---|---|
| Developer | Local development and component tests | Synthetic only | Development owner |
| UAT | Integrated functional, security and user acceptance | Synthetic by default; controlled bank data only with written approval | EFM, IT, Information Security and data owner |
| Production | Approved operational service | Bank-controlled | Formal change and production approvals |

Never connect an experimental model service to production data or expose a developer runtime to the bank network.

## 2. Existing application baseline

The existing EFM-FIR repository has a React/Vite frontend and FastAPI backend with PostgreSQL. Existing Linux deployment manuals are environment-specific. The UAT manual in the repository refers to a particular Ubuntu 24.04 host and historical inspection values. Reconfirm OS, CPU, memory, storage, services, ports, firewall, certificate, DNS, PostgreSQL, application commit and approvals before applying any existing manual.

Do not treat the existing small UAT VM as an AI inference host. Do not repeat storage or LVM changes from a historical manual without fresh checks.

## 3. Proposed AI host requirements

The AI host should be a bank-controlled, isolated server/VM sized after benchmark. Planning ranges only:
- 7B/8B quantized CPU inference: consider 16–32 GB RAM as an initial feasibility range, with latency and concurrency tests.
- GPU-backed inference: some quantized models may require approximately 12–24 GB VRAM; exact model, context and runtime determine capacity.
- Additional disk for model artifacts, embedding model, index, logs, backups and temporary files.
- Separate capacity for OS/runtime and safe headroom. Avoid memory overcommit and noisy-neighbor contention.

These are not procurement specifications. Benchmark exact approved model artifacts with representative synthetic workload.

## 4. Network and firewall

Proposed connectivity:
- User browser → existing approved web/API endpoint over HTTPS.
- Existing EFM-FIR API/AI orchestrator → private inference endpoint over authenticated TLS.
- Analytics service → approved PostgreSQL views using a dedicated read-only identity.
- Retrieval service → approved document repository and private index.
- Monitoring/backup/administration → restricted management network.

Deny public inbound to inference. Deny general outbound internet from inference and retrieval. Allow only explicit ports/hosts approved by network security. Do not expose Ollama's API or a vector database to user VLANs.

## 5. Installation and configuration

No AI runtime, service files, ports, environment variables, model name or package lock are present in the current repository. Therefore this guide intentionally does not provide fabricated installation commands or service names.

After approval, deployment engineering must document and test:
1. approved OS image and patch baseline;
2. service account, file permissions and systemd unit;
3. exact runtime package/version and checksum;
4. model artifact provenance, license and SHA-256;
5. private bind address and TLS/service identity;
6. resource limits, queue/concurrency, timeout and health checks;
7. secret injection from approved secret management;
8. database read-only grants and network ACLs;
9. log routing, retention and monitoring;
10. backup and restore.

Do not use an internet installer on a restricted production host unless approved. Use an internal artifact repository or controlled offline transfer with integrity verification.

## 6. HTTPS and reverse proxy

Continue using the bank-approved web tier and existing EFM-FIR TLS/reverse-proxy arrangement. Do not introduce another Nginx/Caddy layer or change existing listener rules without reviewing the deployed configuration. AI service-to-service traffic must use approved TLS and identity controls even if it stays on a private subnet.

## 7. Service management and monitoring

The eventual service must run under a dedicated non-login service account with least-privilege filesystem access. It must have resource limits, restart policy, readiness/liveness checks, bounded queues and controlled shutdown.

Monitor:
- API/model availability and request errors;
- latency percentiles and queue depth;
- CPU, RAM, GPU VRAM, disk and temperature where relevant;
- model version and artifact hash;
- retrieval/index freshness and ingestion failures;
- authorization denials and suspicious prompt patterns;
- citation validation and output rejection;
- audit pipeline health.

Avoid logging raw prompts, responses or personal data.

## 8. Database and index

No AI migration or vector extension is currently present. Do not apply schema changes. Any future migration requires a reviewed Alembic revision, backup, rollback plan and DBA approval. Analytics should use read-only access. Index rebuild should use approved source files and ACL metadata; test that deletion and permission changes propagate.

## 9. Backup, restore and rollback

Back up configuration, approved model manifest/artifact as permitted, source document references and originals under their owner policy, index rebuild metadata, audit records and required service state. Test restore and index rebuild in UAT. Preserve encryption keys through approved secure backup processes.

Rollback should disable AI routes or stop the AI service while leaving EFM-FIR operational. No incident records should be modified by AI rollback. Define a documented feature flag/kill switch and test it before production.

## 10. Production release gates

Require:
- approved architecture and data flows;
- approved data classifications and document owners;
- AI role/permission matrix;
- model license/provenance review;
- threat model and security test sign-off;
- synthetic UAT and performance/resource evidence;
- backup/restore and rollback evidence;
- monitoring, incident response and operational support;
- EFM business acceptance;
- IT, Information Security, infrastructure, DBA and change approvals.

No production deployment is authorized by this document.
