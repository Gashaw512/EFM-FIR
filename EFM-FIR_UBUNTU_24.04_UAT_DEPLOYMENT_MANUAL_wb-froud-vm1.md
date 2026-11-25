# EFM-FIR COMPLETE LINUX DEPLOYMENT MANUAL

## Ubuntu 24.04 LTS -- UAT Deployment, PostgreSQL Configuration, Security and Production Transition Guide

**Version:** 2.0 \| **Prepared:** 25 November 2026 \| **Target:**
`wb-froud-vm1` (`172.16.23.22`)\
**Repository:** https://github.com/Gashaw512/EFM-FIR \| **Branch:**
`master`\
**Verified commit:** `735ef88b81d79f5159bd6d1da10588b6ee432ac9`\
**Stage:** Internal UAT only \| **Classification:** Confidential --
Internal Use Only

> This document is an operational deployment guide. It does not
> constitute formal security, architecture, privacy, regulatory,
> infrastructure or production approval from Wegagen Bank.

This guide is based on the supplied server inventory and repository
inspection at the commit above. It does not mean the VM was changed or
deployment has occurred. Re-run read-only checks before each change.

## Document control

  -----------------------------------------------------------------------
  Version                 Date                    Description
  ----------------------- ----------------------- -----------------------
  1.0                     25 Nov 2026             Earlier manual for a
                                                  different host; not
                                                  applicable here

  2.0                     25 Nov 2026             Reworked for
                                                  `wb-froud-vm1`,
                                                  GlobaLeaks isolation
                                                  and current
                                                  source/migrations
  -----------------------------------------------------------------------

## Table of contents

1.  Introduction and architecture
2.  Prerequisites and approvals
3.  Inspect the existing server
4.  Download and inspect the repository
5.  Verify the application architecture
6.  Prepare the frontend
7.  Prepare backend dependencies
8.  Create and verify the release bundle
9.  Prepare Linux accounts and directories
10. Install backend dependencies
11. Install PostgreSQL
12. Configure application secrets
13. Configure Alembic migrations
14. Configure the initial administrator
15. Configure FastAPI with systemd
16. Configure frontend hosting and reverse proxy
17. Network and firewall configuration
18. UAT application testing
19. Backup and recovery
20. Maintenance and monitoring
21. Troubleshooting
22. Security and production readiness
23. Final deployment checklist

## Executive summary and confirmed baseline

The objective is an isolated EFM-FIR UAT deployment on `wb-froud-vm1`
without interrupting or changing GlobaLeaks, Tor, ClamAV, Auditd, SSH,
networking or any other existing service.

  ---------------------------------------------------------------------
  Item                               Supplied inspection value
  ---------------------------------- ----------------------------------
  Host / OS                          `wb-froud-vm1`, Ubuntu 24.04.4 LTS
                                     (`noble`)

  Architecture / hypervisor          x86-64 / KVM

  Private IP / gateway / interface   `172.16.23.22` / `172.16.23.1` /
                                     `ens3`

  Login account                      `fraud`

  CPU / RAM / swap                   2 vCPU / 7.8 GiB / 4 GiB

  Disk                               50 GB virtual; root ext4 40 GB;
                                     \~12 GB used, \~27 GB free

  LVM                                `/dev/sda3` → `ubuntu-vg` →
                                     `ubuntu-lv`; \~8 GB VG free

  Python / Git                       3.12.3 / 2.43.0

  Node / npm                         v22.23.0 / 10.9.0

  PostgreSQL                         Not installed at last inspection

  Nginx / Apache                     Not installed at last inspection

  Caddy                              Not checked

  GlobaLeaks                         `globaleaks.service`, active;
                                     \~305 MB RSS at last inspection

  Tor                                Existing process PID 616639 at
                                     last inspection

  GlobaLeaks ports                   8080 and 8443, all interfaces

  Other existing services            ClamAV, Freshclam, SSH, Auditd,
                                     logging, networking
  ---------------------------------------------------------------------

The root logical volume has already been extended to 40 GB. **Do not
repeat LVM expansion.** Do not consume the remaining volume-group
capacity without a separately approved storage plan. PIDs and resource
figures can change; fresh measurements and systemd state are
authoritative.

### Repository facts verified at commit `735ef88b81d79f5159bd6d1da10588b6ee432ac9`

-   FastAPI entry point: `backend/app/main.py`; ASGI target
    `app.main:app`.
-   Dependencies: `backend/requirements.txt`.
-   Alembic: `backend/alembic.ini`, `backend/migrations/env.py`.
-   Migration chain: `0001 → 0002 → 0003 → 0004 → 0005 → 0006 → 0007`;
    current head is `0007`.
-   Frontend: React 18, TypeScript, Vite 5; lockfile version 3.
-   Build: `npm ci`, then `VITE_API_BASE_URL=/api npm run build`.
-   API routers use `/api`; health endpoints are `/api/health` and
    `/api/health/db`.
-   Authentication: JWT bearer token, Argon2id password hashes,
    persisted token revocation.
-   Sensitive data: Fernet-based encryption derived from configured key
    material and HMAC-SHA256 exact-match lookup.
-   Administrator script: `backend/scripts/create_admin.py`.
-   Reference data: `backend/scripts/seed_reference_data.py`.
-   `backend/scripts/seed_uat_data.py` is not suitable for the actual
    app database: it requires revision `0005`, whereas current head is
    `0007`, and refuses the configured application database.
-   `DEPLOYMENT_READINESS.md` contains stale migration statements. Use
    actual migration files in the deployed commit.
-   This is an incident registry/historical retrieval application; do
    not represent it as a Clari5 replacement, real-time transaction
    monitoring or automatic fraud-blocking engine.

## 1. Introduction and architecture

EFM-FIR is an internal Enterprise Fraud Management Fraud Incident
Registry. It supports incident registration, review, search and
historical retrieval, with related entity, victim, indicator, reporting
and audit functions.

  ---------------------------------------------------------------------
  Technology                         Role
  ---------------------------------- ----------------------------------
  Ubuntu                             Host operating system

  Python 3.12 / FastAPI / Uvicorn    API runtime and ASGI server

  SQLAlchemy / Alembic               Database access and schema
                                     migration

  PostgreSQL                         Persistent relational database

  React / TypeScript / Vite          Browser interface and build

  JWT / Argon2id                     Token authentication and password
                                     hashing

  Fernet / HMAC-SHA256               Sensitive-field encryption and
                                     exact-match lookup

  systemd                            Process supervision

  Approved web tier                  Static hosting and API reverse
                                     proxy
  ---------------------------------------------------------------------

``` mermaid
flowchart LR
 U[Authorized UAT browser] --> W[Approved web tier]
 W --> F[React static dist files]
 W -->|/api/*| A[FastAPI 127.0.0.1:8000]
 A --> P[(Dedicated PostgreSQL efm_fir_uat)]
 G[Existing GlobaLeaks] --- T[Tor]
 G --- C[ClamAV / Freshclam]
 G --- S[SSH / Auditd / system services]
```

GlobaLeaks, Tor, ClamAV and other services are separate and untouched.
EFM-FIR must not share their data, account, database, ports or
configuration. UAT is not production. Production requires separate
architecture, security, privacy, capacity, backup/recovery and change
approvals.

## 2. Prerequisites and approvals

  ---------------------------------------------------------------------
  Task                               Owner / approval
  ---------------------------------- ----------------------------------
  Read-only inventory                Linux administrator

  OS packages and repositories       Linux administrator + change
                                     authority

  PostgreSQL version, host, backup   DBA

  DB and role creation               DBA

  App account and paths              Linux administrator

  DNS, TLS, web port, firewall       Network/security team

  Release commit, artifact and       Application owner/security
  dependency scan                    

  Migration and restore plan         DBA + application owner

  Reference data and incident codes  EFM records/reference-data owner

  Named administrator and UAT        EFM owner
  accounts                           

  UAT acceptance                     EFM business owner + IT

  Production transition              Separate change board approval
  ---------------------------------------------------------------------

Node 22 is listed as an LTS line by the official Node.js release
schedule at the date of this document. Node 24 and 26 are also LTS
lines. Use the bank-approved LTS version on the build host; the
repository has no explicit `engines` constraint, so validate the exact
build. Node is build-only; static frontend serving does not require
Node.

**Stop conditions:** GlobaLeaks unhealthy; host identity mismatch;
unknown listener conflict; unapproved package source; unexpected
database/tables/revision; missing key recovery; insufficient resource
headroom; or no approved web port/TLS/network path.

## 3. Inspect the existing server

Run these read-only commands on `wb-froud-vm1` as `fraud` over approved
SSH. Use `sudo` only where shown.

``` bash
hostnamectl
cat /etc/os-release
uname -a
id
date --iso-8601=seconds
lscpu
free -h
swapon --show
uptime
df -hT /
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
sudo pvs
sudo vgs
sudo lvs -a -o +devices
systemctl is-active globaleaks.service
systemctl status globaleaks.service --no-pager
systemctl --no-pager --type=service --state=running
sudo ss -lntup
```

Expected identity: `wb-froud-vm1`, Ubuntu 24.04.4 (`noble`), x86-64.
Expected supplied LVM: `/dev/sda3`, `ubuntu-vg`, `ubuntu-lv`, `/`, ext4,
\~40 GB. These commands inspect only. Do not run `pvresize`, `lvextend`,
`resize2fs`, `mkfs` or partitioning commands.

Confirm GlobaLeaks and port ownership:

``` bash
systemctl is-active globaleaks.service
systemctl show globaleaks.service -p ActiveState -p SubState -p MainPID
sudo ss -lntup | grep -E ':(22|8080|8443|443|8000|5432)\\b' || true
```

The old PID is not permanent. Do not kill processes to free a port.
Ports 8080 and 8443 must remain with GlobaLeaks. Port 443 is excluded
unless a formal infrastructure change explicitly authorizes it.

Check web servers and runtimes:

``` bash
for unit in caddy nginx apache2; do printf '%s: ' "$unit"; systemctl is-active "$unit" 2>/dev/null || true; done
command -v caddy || true
command -v nginx || true
command -v apache2 || true
python3 --version
python3 -m pip --version
git --version
node --version
npm --version
psql --version 2>/dev/null || true
pg_lsclusters 2>/dev/null || true
```

Check networking:

``` bash
ip -br address
ip route
getent hosts github.com
curl -I --connect-timeout 10 https://github.com/
```

The supplied inspection reported GitHub DNS/HTTPS working. That does not
prove all package repositories work. Test only approved sources. Do not
bypass proxies, TLS inspection or egress controls.

Capture baseline evidence in an approved location:

``` bash
mkdir -p "$HOME/efm-fir-precheck"
date --iso-8601=seconds > "$HOME/efm-fir-precheck/captured-at.txt"
hostnamectl > "$HOME/efm-fir-precheck/hostname.txt"
free -h > "$HOME/efm-fir-precheck/memory.txt"
df -hT > "$HOME/efm-fir-precheck/disk.txt"
sudo ss -lntup > "$HOME/efm-fir-precheck/listeners.txt"
systemctl status globaleaks.service --no-pager > "$HOME/efm-fir-precheck/globaleaks.txt"
```

## 4. Download and inspect the repository

Use the exact approved commit, not an unrecorded moving branch tip. On
an approved Linux build workstation:

``` bash
git clone --branch master --single-branch https://github.com/Gashaw512/EFM-FIR.git
cd EFM-FIR
git checkout 735ef88b81d79f5159bd6d1da10588b6ee432ac9
git status --short
git rev-parse HEAD
```

Expected commit: `735ef88b81d79f5159bd6d1da10588b6ee432ac9`; clean
status prints no output. If online access is unavailable, obtain a
source archive from the repository owner through the bank-approved
transfer process and verify its commit/manifest. Windows may be used to
inspect/download ZIP, but build Linux wheels on a compatible Linux build
environment.

Important paths:

``` text
backend/app/{api,core,db,models,schemas,services}/
backend/migrations/versions/
backend/scripts/
backend/tests/
backend/.env.example
backend/alembic.ini
backend/requirements.txt
frontend/src/
frontend/package.json
frontend/package-lock.json
frontend/vite.config.ts
LINUX_DEPLOYMENT_GUIDE.md
DEPLOYMENT_READINESS.md
```

Inspect:

``` bash
find . -maxdepth 3 -type d -not -path '*/.git*' | sort
find backend/migrations/versions -maxdepth 1 -type f -name '*.py' | sort
sed -n '1,220p' backend/requirements.txt
sed -n '1,220p' frontend/package.json
sed -n '1,180p' backend/app/core/config.py
```

Never display `.env` or secrets in a shared terminal, ticket or
screenshot.

## 5. Verify the application architecture

-   `backend/app/main.py` creates FastAPI object `app`, includes
    health/auth/users/incidents/dashboard/reference/reports/audit/entities/victims/indicators
    routers under `/api`. Uvicorn target is `app.main:app`.
-   `backend/app/core/config.py` reads process environment and can read
    `backend/.env`; process environment wins.
-   `backend/app/db/session.py` creates SQLAlchemy engine from
    `DATABASE_URL`, with `pool_pre_ping=True`.
-   `backend/migrations/env.py` reads `DATABASE_URL`; therefore run
    migrations with migration-role connection, not runtime credentials.
-   Models are imported through `backend/app/models/__init__.py`.
-   Password hashing is Argon2id. JWT claims include `sub`, `jti`,
    `iat`, `exp`, issuer `efm-fir`; allowed algorithms are HS256, HS384
    and HS512.
-   Logout records revoked token identifiers in PostgreSQL. Login
    successes/failures are audited.
-   Permission/role definitions are in `backend/app/core/permissions.py`
    and `backend/app/services/rbac.py`.
-   `backend/app/services/field_crypto.py` derives a Fernet key from
    SHA-256 of `FIELD_ENCRYPTION_KEY` material; HMAC-SHA256 lookup uses
    `HMAC_LOOKUP_KEY`.

Verified settings in `backend/app/core/config.py`:

  ---------------------------------------------------------------------
  Variable                           Purpose / rule
  ---------------------------------- ----------------------------------
  `DATABASE_URL`                     Required SQLAlchemy PostgreSQL URL

  `APP_ENV`                          Defaults to development; set
                                     `production` for UAT deployment

  `JWT_SECRET`                       At least 32 characters

  `JWT_ALGORITHM`                    Default HS256; only HS256/384/512
                                     accepted

  `ACCESS_TOKEN_EXPIRE_MINUTES`      Default 30; confirm bank policy

  `FIELD_ENCRYPTION_KEY`             At least 32 UTF-8 bytes; not
                                     placeholder

  `HMAC_LOOKUP_KEY`                  At least 32 UTF-8 bytes; not
                                     placeholder

  `INCIDENT_ID_PREFIX`               Default `EFM-FRD`; confirm records
                                     policy

  `INCIDENT_ID_SEQ_DIGITS`           Default 6; confirm records policy

  `CORS_ORIGINS`                     Comma-separated allowed browser
                                     origins; default is development
                                     localhost
  ---------------------------------------------------------------------

`GET /api/health` is liveness (`{"status":"ok"}`). `GET /api/health/db`
executes `SELECT 1` and returns 503 if DB is unreachable. These
endpoints do not prove business acceptance.

## 6. Prepare the frontend

`frontend/package.json` defines `npm run build` as
`tsc -b && vite build`. React 18, TypeScript and Vite 5 are used.
`package-lock.json` is lockfile version 3. Vite's port 5173 is
development-only. Production serves `frontend/dist` as static files.

On the approved build host:

``` bash
cd EFM-FIR/frontend
node --version
npm --version
npm ci
VITE_API_BASE_URL=/api npm run build
test -s dist/index.html
find dist -maxdepth 2 -type f | sort | head -50
```

`npm ci` installs from the lockfile. Do not use `npm install` to
silently rewrite it. If the build fails, resolve dependency/TypeScript
errors in a reviewed source commit. Do not use `--force`, disable TLS or
bypass type checking. Do not run `npm run dev` or `vite preview` as the
deployed user-facing service.

## 7. Prepare backend dependencies

Actual `backend/requirements.txt`:

``` text
fastapi>=0.115,<1.0
uvicorn[standard]>=0.30,<1.0
SQLAlchemy>=2.0,<2.1
alembic>=1.13,<2.0
psycopg[binary]>=3.2,<4.0
pydantic>=2.8,<3.0
pydantic-settings>=2.4,<3.0
argon2-cffi>=23.1,<26.0
PyJWT>=2.9,<3.0
python-multipart>=0.0.9
openpyxl>=3.1,<4.0
cryptography>=43.0
pytest>=8.0,<9.0
httpx>=0.27,<1.0
```

Version ranges are not a fully pinned Python lock. Resolve exact
versions in the approved build environment, scan them, record the
package inventory and retain artifacts. A reviewed constraints/lock file
is recommended before production.

Create a venv; never install app dependencies globally into Ubuntu's
system Python:

``` bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python --version
python -m pip --version
```

On an approved Linux build host:

``` bash
cd EFM-FIR/backend
mkdir -p ../release/python-wheelhouse
python3 -m pip download --only-binary=:all: --dest ../release/python-wheelhouse -r requirements.txt
```

If a wheel is unavailable, stop and prepare an approved compatible
artifact. On target install offline:

``` bash
/opt/efm-fir/venv/bin/python -m pip install --no-index \
  --find-links=/opt/efm-fir/releases/RELEASE_ID/python-wheelhouse \
  -r /opt/efm-fir/current/backend/requirements.txt
/opt/efm-fir/venv/bin/python -m pip check
/opt/efm-fir/venv/bin/python -m pip list --format=freeze
```

Replace `RELEASE_ID`. Do not run pytest against UAT; test fixtures may
create or drop test schema. Use an isolated CI/test DB only.

## 8. Create and verify the release bundle

Build this structure:

``` text
release/
  backend/                 # app, migrations, scripts, requirements.txt, alembic.ini
  frontend/dist/            # Vite production output
  python-wheelhouse/        # approved Linux/Python-compatible wheels
  RELEASE-MANIFEST.txt
  SHA256SUMS
```

Exclude `.env`, secrets, private keys, real banking records, local
databases, `.git`, `node_modules`, test output with sensitive data and
unreviewed files.

Manifest must record app, UAT environment, repository, branch, commit,
UTC build time, builder, Python/Node/npm versions, build commands,
dependency scan, migration head 0007, approval ticket and release owner.

From the directory containing `release/`:

``` bash
cd release
find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
sha256sum -c SHA256SUMS
tar -czf EFM-FIR-RELEASE_ID.tar.gz release
sha256sum EFM-FIR-RELEASE_ID.tar.gz > EFM-FIR-RELEASE_ID.tar.gz.sha256
```

Transfer only through the approved artifact channel. On target, verify
archive checksum first, extract as an unprivileged staging user into a
new directory, then verify internal checksums. Never extract an
unverified archive as root.

## 9. Prepare Linux accounts and directories

Proposed paths:

``` text
/opt/efm-fir/                  application root
/opt/efm-fir/releases/         immutable releases
/opt/efm-fir/current           active-release symlink
/opt/efm-fir/venv/             Python environment
/etc/efm-fir/                  protected configuration
/var/lib/efm-fir/              app state, if required
```

Check for pre-existing names/paths before creation:

``` bash
getent passwd efmfir || true
getent group efmfir || true
sudo ls -ld /opt/efm-fir /etc/efm-fir /var/lib/efm-fir 2>/dev/null || true
```

If any exists, inspect first; never overwrite. After administrator
approval:

``` bash
sudo adduser --system --group --home /var/lib/efm-fir --no-create-home efmfir
sudo install -d -o root -g root -m 0755 /opt/efm-fir
sudo install -d -o root -g root -m 0755 /opt/efm-fir/releases
sudo install -d -o root -g efmfir -m 0750 /etc/efm-fir
sudo install -d -o efmfir -g efmfir -m 0750 /var/lib/efm-fir
sudo python3 -m venv /opt/efm-fir/venv
```

The service account has no sudo or interactive SSH. Release code is
root-owned and not writable by the running application. Promote only
checksum-verified release content; create `/opt/efm-fir/current` as a
symlink to the selected release. Do not give the service broad write
permissions.

## 10. Install backend dependencies

Verify Python 3.12.3 again. If `python3 -m venv` fails, request the
approved `python3-venv` package. Do not replace `/usr/bin/python3` or
use `sudo pip`.

``` bash
sudo /opt/efm-fir/venv/bin/python -m pip install --no-index \
  --find-links=/opt/efm-fir/releases/RELEASE_ID/python-wheelhouse \
  -r /opt/efm-fir/current/backend/requirements.txt
sudo /opt/efm-fir/venv/bin/python -m pip check
```

After environment configuration exists, test imports as the service
account:

``` bash
sudo -u efmfir bash -c 'cd /opt/efm-fir/current/backend && /opt/efm-fir/venv/bin/python -c "from app.main import app; print(app.title)"'
```

If imports fail, inspect logs and settings without printing secrets. Do
not start as root.

## 11. Install PostgreSQL

**DBA approval required.** Decide whether PostgreSQL is local or a
separate approved DB host. The following is for a new local UAT database
only.

Ubuntu Server documentation describes `sudo apt install postgresql`.
Check configured repositories first:

``` bash
apt-cache policy postgresql postgresql-client
```

After approval:

``` bash
sudo apt update
sudo apt install postgresql postgresql-client
psql --version
pg_lsclusters
systemctl status postgresql --no-pager
```

Ubuntu package version can vary; use `pg_lsclusters`, not an assumed
major version. Keep PostgreSQL resource settings conservative; do not
tune by guesswork.

Inspect config paths and listener:

``` bash
sudo -u postgres psql -Atc "SHOW config_file;"
sudo -u postgres psql -Atc "SHOW hba_file;"
sudo -u postgres psql -Atc "SHOW listen_addresses;"
sudo -u postgres psql -Atc "SHOW port;"
```

For local DB, bind to localhost only. Never bind to `0.0.0.0` or expose
5432 to user networks.

Create dedicated roles/database as `postgres`:

``` bash
sudo -u postgres psql
```

At `psql` prompt:

``` sql
SET password_encryption = 'scram-sha-256';
CREATE ROLE efmfir_migrator LOGIN;
CREATE ROLE efmfir_app LOGIN;
\\password efmfir_migrator
\\password efmfir_app
CREATE DATABASE efm_fir_uat OWNER efmfir_migrator;
\\connect efm_fir_uat
ALTER SCHEMA public OWNER TO efmfir_migrator;
GRANT CONNECT ON DATABASE efm_fir_uat TO efmfir_app;
GRANT USAGE ON SCHEMA public TO efmfir_app;
ALTER DEFAULT PRIVILEGES FOR ROLE efmfir_migrator IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO efmfir_app;
ALTER DEFAULT PRIVILEGES FOR ROLE efmfir_migrator IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO efmfir_app;
\\q
```

`\password` prompts interactively; do not put passwords in SQL files,
shell commands or history. This SQL is for a new empty DB. If it exists
or contains objects, stop and have DBA inspect.

Inspect the active `pg_hba.conf` before editing. Preserve existing
rules. Specific local TCP rules may be:

``` text
host    efm_fir_uat    efmfir_app       127.0.0.1/32    scram-sha-256
host    efm_fir_uat    efmfir_migrator  127.0.0.1/32    scram-sha-256
```

Add IPv6 loopback only if required. Do not replace the entire file. Back
it up and obtain DBA approval before changing it. Reload after approval:

``` bash
sudo -u postgres psql -c "SELECT pg_reload_conf();"
```

After migrations, grant runtime DML on existing objects:

``` sql
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO efmfir_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO efmfir_app;
```

Verify roles, schema, listener and service:

``` bash
sudo -u postgres psql -d efm_fir_uat -c '\\du'
sudo -u postgres psql -d efm_fir_uat -c '\\dn+'
sudo ss -lntp | grep ':5432' || true
systemctl is-active globaleaks.service
sudo ss -lntup | grep -E ':(8080|8443)\\b'
```

`efmfir_migrator` owns schema and runs DDL. `efmfir_app` gets only
required DML. Do not grant superuser or schema ownership to the app
role.

## 12. Configure application secrets

Generate independent high-entropy secrets through the approved secrets
manager. Do not use examples as actual credentials. JWT secret must be
at least 32 characters. `FIELD_ENCRYPTION_KEY` and `HMAC_LOOKUP_KEY`
must each be at least 32 UTF-8 bytes and not placeholders. Do not reuse
keys.

The encryption implementation derives a Fernet key from SHA-256 of the
configured string; it does not simply expect a raw Fernet key pasted
from another tool. Loss/change of the field encryption key can make
stored ciphertext unreadable. Loss/change of HMAC key can break
exact-match lookup. Keep secure recovery copies.

Create `/etc/efm-fir/runtime.env` as root-owned and readable by the
service group:

``` bash
sudo install -o root -g efmfir -m 0640 /dev/null /etc/efm-fir/runtime.env
sudoedit /etc/efm-fir/runtime.env
sudo chown root:efmfir /etc/efm-fir/runtime.env
sudo chmod 0640 /etc/efm-fir/runtime.env
sudo stat -c '%U %G %a %n' /etc/efm-fir/runtime.env
```

Template (replace placeholders; never commit it):

``` ini
APP_ENV=production
DATABASE_URL=postgresql+psycopg://efmfir_app@127.0.0.1:5432/efm_fir_uat
JWT_SECRET=<SECRET_FROM_APPROVED_STORE>
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
FIELD_ENCRYPTION_KEY=<INDEPENDENT_SECRET_32_UTF8_BYTES_MINIMUM>
HMAC_LOOKUP_KEY=<INDEPENDENT_SECRET_32_UTF8_BYTES_MINIMUM>
INCIDENT_ID_PREFIX=EFM-FRD
INCIDENT_ID_SEQ_DIGITS=6
CORS_ORIGINS=http://172.16.23.22:<APPROVED_PORT>
```

The URI intentionally omits password; use an approved
`PGPASSFILE`/secret manager. If password is embedded by approved design,
percent-encode reserved URL characters and protect the file. Confirm
token lifetime, incident prefix/sequence and CORS origin with owners.
The CORS origin must match the browser origin exactly. Same-origin
proxying avoids unnecessary cross-origin calls.

Do not `cat` the completed env file. Verify metadata only. Never print
secrets or place them in Git. Rotation requires a tested design; it is
not a casual edit.

## 13. Configure Alembic migrations

Verified chain:

  Revision   File                                            Parent
  ---------- ----------------------------------------------- --------
  0001       `0001_initial_schema.py`                        none
  0002       `0002_auth_and_dashboard_support.py`            0001
  0003       `0003_incident_severity_control_gap.py`         0002
  0004       `0004_admin_incident_oversight_permission.py`   0003
  0005       `0005_historical_intelligence.py`               0004
  0006       `0006_type_coded_incident_references.py`        0005
  0007       `0007_nullable_historical_import_values.py`     0006

Current source head is `0007`. Database revision is a separate fact.
First confirm exact server, database, role and change ticket. A new
empty DB may not yet have `alembic_version`; an existing DB with unknown
tables/revision is a stop condition.

From backend, with `DATABASE_URL` injected securely for
`efmfir_migrator`:

``` bash
alembic history
alembic heads
alembic current
```

Expected repository head is 0007. Before applying, DBA verifies backup,
migration SQL, database identity and approval. Then:

``` bash
alembic upgrade head
alembic current
```

Expected current revision: 0007. Never run automatically on API startup.
Do not run against any other app database. Revision 0001 is a frozen,
forward-only baseline; revisions 0005--0007 also reject downgrade. Do not
use `alembic downgrade` as a rollback plan.

**Critical seed mismatch:** `backend/scripts/seed_uat_data.py` requires
exactly revision `0005` and explicitly refuses the configured
application database. Current source head is `0007`. **Do not run it
against `efm_fir_uat`; do not bypass its guard or edit
`alembic_version`.** If a demo dataset is needed, update and review the
script for a separate disposable database, test it there, and retain
evidence. For the actual UAT application, create approved synthetic
records through the UI.

`backend/scripts/seed_reference_data.py` is idempotent for names but
writes to DB. It seeds fraud types, sources, statuses and roles and
syncs RBAC. Branches/reporting channels must be supplied by the bank.
Run only on a confirmed new UAT DB with DBA and reference-data owner
approval:

``` bash
python -m scripts.seed_reference_data
```

Only three sample fraud types have configured codes in the script. Other
types remain unconfigured until the authorized records owner assigns
approved codes. Do not assume the example list is the complete bank
taxonomy.

## 14. Configure the initial administrator

Actual script: `backend/scripts/create_admin.py`. It accepts
`--username`, `--full-name`, optional `--email`; reads
`EFM_ADMIN_PASSWORD` or prompts twice without echo; requires at least 12
characters, uppercase, lowercase and digit; refuses a second active
System Administrator unless `--allow-additional` is used; creates an
active user and records `ADMIN_BOOTSTRAPPED`.

After migrations and approved reference/RBAC setup, confirm the one-off
process points to `efm_fir_uat` using secure connection injection. Use
the named, authorized administrator identity:

``` bash
cd /opt/efm-fir/current/backend
python -m scripts.create_admin --username <approved_username> --full-name "<Approved Full Name>" --email <approved_email>
```

Replace placeholders; do not put password in command. If an active
administrator already exists, verify ownership and do not use
`--allow-additional` without explicit approval. Log in through the
approved URL and verify role and audit event. Deliver credentials
through approved channel.

## 15. Configure FastAPI with systemd

FastAPI must bind only to `127.0.0.1:8000`; use one worker initially. Do
not use `--reload`.

Create `/etc/systemd/system/efm-fir-api.service` after approval:

``` ini
[Unit]
Description=EFM-FIR FastAPI UAT
Wants=network-online.target
After=network-online.target postgresql.service

[Service]
Type=simple
User=efmfir
Group=efmfir
WorkingDirectory=/opt/efm-fir/current/backend
EnvironmentFile=/etc/efm-fir/runtime.env
Environment=PYTHONDONTWRITEBYTECODE=1
Environment=PYTHONUNBUFFERED=1
ExecStart=/opt/efm-fir/venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
Restart=on-failure
RestartSec=5
TimeoutStopSec=30
UMask=0027
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ProtectKernelTunables=true
ProtectKernelModules=true
ProtectControlGroups=true
RestrictSUIDSGID=true
LockPersonality=true
ReadWritePaths=/var/lib/efm-fir

[Install]
WantedBy=multi-user.target
```

Review sandbox options with Linux administrator; adjust only the
writable path the app actually needs. Do not add broad write access or a
speculative low memory cap. `After=postgresql.service` is for local
PostgreSQL only; adjust if using remote DB.

Validate/start only after DB, secrets and migration are ready:

``` bash
sudo systemd-analyze verify /etc/systemd/system/efm-fir-api.service
sudo systemctl daemon-reload
sudo systemctl enable --now efm-fir-api.service
sudo systemctl status efm-fir-api.service --no-pager
sudo journalctl -u efm-fir-api.service -n 100 --no-pager
sudo ss -lntp | grep ':8000'
curl --fail --silent --show-error http://127.0.0.1:8000/api/health
curl --fail --silent --show-error http://127.0.0.1:8000/api/health/db
```

Expected listener is `127.0.0.1:8000`, liveness `{"status":"ok"}`,
readiness `{"status":"ok","database":"connected"}`. Do not expose 8000
to user networks. Manage only this unit; never restart GlobaLeaks to
troubleshoot EFM-FIR.

## 16. Configure frontend hosting and reverse proxy

No EFM-FIR web port is selected in this manual. 8080 and 8443 are
occupied by GlobaLeaks; 443 is excluded unless formally authorized.
Caddy is unchecked; Nginx/Apache absent at last inspection. A port not
currently listening is not automatically approved.

Inspect Caddy, its unit/config and all listeners before considering
reuse. Never overwrite a shared Caddy/Nginx config. If no approved web
server exists, request installation approval. The production build is
`frontend/dist`; no Node service is needed.

If Caddy and a port are approved, this HTTP-only template is for a
controlled UAT network or an approved upstream TLS terminator. Replace
`APPROVED_PORT` with the exact authorized numeric port:

``` caddyfile
http://172.16.23.22:APPROVED_PORT {
    @api path /api/*
    handle @api {
        reverse_proxy 127.0.0.1:8000
    }
    handle {
        root * /opt/efm-fir/current/frontend/dist
        try_files {path} /index.html
        file_server
    }
}
```

This preserves `/api` because FastAPI routes are mounted under `/api`.
Do not use `handle_path` unless intentionally stripping the prefix.
`try_files` provides SPA fallback for React routes. The web account may
read static assets but must not modify release code or access
secrets/backend source.

Validate before reload:

``` bash
sudo caddy validate --config /etc/caddy/Caddyfile
```

Only reload an EFM-FIR-specific approved change. If Caddy is shared,
obtain its service owner's approval. For direct TLS, obtain approved DNS
name, bank-issued certificate/key paths and security review; do not
enable public ACME issuance or assume HTTP is acceptable for user
access.

Test with the approved port:

``` bash
curl -I http://127.0.0.1:APPROVED_PORT/
curl -i http://127.0.0.1:APPROVED_PORT/api/health
curl -i http://127.0.0.1:APPROVED_PORT/api/health/db
```

## 17. Network and firewall configuration

  Source                      Destination                  Port Purpose
  --------------------------- ------------- ------------------- -----------------------
  Approved UAT user subnets   VM              `<APPROVED_PORT>` Browser
  Local web tier              `127.0.0.1`                  8000 API proxy
  API                         `127.0.0.1`                  5432 Local PostgreSQL
  Admin workstation           VM                             22 Existing approved SSH

No inbound user rule for 8000 or 5432. Read-only inspection:

``` bash
sudo ufw status verbose
sudo nft list ruleset
sudo iptables -S
ip route
```

Never blindly run `ufw enable`, `ufw allow`, `ufw reset`, `iptables -F`,
`nft flush ruleset` or route changes. Network/security team approves
hostname, port, source subnets, protocol, TLS termination, firewall and
monitoring. Do not use 8080/8443/443 unless explicitly authorized.

## 18. UAT application testing

Use synthetic data only. No real customer/account/card/employee/case
records without explicit data-owner and privacy approval. Use artificial
identifiers and `.invalid` email domains.

Pre-test:

``` bash
systemctl is-active globaleaks.service
systemctl is-active efm-fir-api.service
sudo ss -lntup
curl --fail --silent http://127.0.0.1:8000/api/health
curl --fail --silent http://127.0.0.1:8000/api/health/db
free -h
df -h /
uptime
ps -eo pid,comm,rss,%cpu --sort=-rss | head -20
```

  -----------------------------------------------------------------------
  ID                      Scenario                Expected result
  ----------------------- ----------------------- -----------------------
  UAT-01                  Open approved URL       Login loads

  UAT-02/03               Valid/invalid login     Authorized access or
                                                  generic denial; audit
                                                  event

  UAT-04/05               Logout/expired token    Revoked/expired token
                                                  rejected

  UAT-06/07               Role access and denial  Permissions enforced by
                                                  API

  UAT-08/09               Save draft / submit     Correct draft or
                          incident                existing review
                                                  workflow

  UAT-10                  Required field omitted  Clear validation error

  UAT-11/12               ID preview /            Preview only;
                          unconfigured type       unconfigured type
                                                  blocked

  UAT-13/14               Amounts, currency,      Correct currency/net
                          recovery \> loss        loss; invalid recovery
                                                  rejected

  UAT-15/16               Search and details      Correct authorized
                                                  results

  UAT-17                  Entity/victim links     Existing profile
                                                  linked; no automatic
                                                  profile creation

  UAT-18                  Indicator exact-match   HMAC lookup works with
                                                  approved key

  UAT-19/20               Reports and audit       Permission checks and
                                                  audit events correct

  UAT-21                  Reference data          Only approved values
                                                  shown

  UAT-22                  Browser refresh/deep    SPA fallback works
                          route                   

  UAT-23                  API/DB failure          Safe error; no
                                                  secrets/stack trace

  UAT-24                  Encryption/masking      Correct encryption and
                                                  authorized reveal

  UAT-25                  Coexistence             GlobaLeaks active,
                                                  ports unchanged
  -----------------------------------------------------------------------

Run automated tests only in an isolated CI/test database. Inspect
`backend/tests/conftest.py` and fixture teardown first. Never run pytest
with the UAT URL. UAT exit requires business acceptance, operational
review, security risk disposition, restore evidence and tracked defects.

## 19. Backup and recovery

DBA owns database backup/restore. Agree on schedule, retention,
encryption, off-host storage, RPO/RTO and restore testing before UAT
data is entered.

Example custom-format logical backup, only by DBA to an approved
protected destination:

``` bash
pg_dump --format=custom --no-owner --file=/approved/backup/path/efm_fir_uat_YYYYMMDD_HHMM.dump efm_fir_uat
pg_restore --list /approved/backup/path/efm_fir_uat_YYYYMMDD_HHMM.dump
sha256sum /approved/backup/path/efm_fir_uat_YYYYMMDD_HHMM.dump
```

A readable archive is not proof of recoverability. Restore into a
separate recovery DB and verify schema revision, data, application and
key access. Never restore over active UAT without approved recovery
plan.

Back up `FIELD_ENCRYPTION_KEY` and `HMAC_LOOKUP_KEY` securely with the
DB backup. Database restore without matching encryption key may leave
encrypted values unreadable. Key recovery and DB restore must be tested
together.

Application rollback can switch `current` to a prior approved release
and restart only EFM-FIR. It does not reverse schema changes. Migrations
0001 is forward-only, as are 0005--0007; do not use `alembic downgrade`.
DBA/application owner must choose a tested forward fix or approved
restore. Restore can lose writes after backup.

## 20. Maintenance and monitoring

``` bash
systemctl status efm-fir-api.service --no-pager
systemctl is-active postgresql.service
systemctl is-active globaleaks.service
sudo journalctl -u efm-fir-api.service --since "1 hour ago" --no-pager
sudo journalctl -u postgresql.service --since "1 hour ago" --no-pager
free -h
df -hT
uptime
ps -eo pid,comm,rss,%cpu --sort=-rss | head -20
sudo ss -s
```

Monitor RAM/swap, CPU and ClamAV activity, disk/database growth, API
restarts/errors, DB connections, backup/restore evidence, GlobaLeaks
health and original listeners. Do not log tokens, passwords, keys, full
identifiers, sensitive request bodies or connection strings. Patch only
through change management. Do not reboot or mass-upgrade this co-host
without coordination with GlobaLeaks owner.

## 21. Troubleshooting

  -----------------------------------------------------------------------------------------------------
  Symptom                 Diagnostic / safe response                            Never do
  ----------------------- ----------------------------------------------------- -----------------------
  GitHub DNS/HTTPS        `getent hosts github.com`;                            Bypass proxy/TLS
  failure                 `curl -I --connect-timeout 10 https://github.com/`;   controls
                          request network support or approved artifact transfer 

  Package unavailable     `apt-cache policy <package>`; confirm approved Noble  Add random repositories
                          mirror                                                

  npm/TypeScript failure  Check Node/npm, lockfile, `npm ci`, `npm run build`;  `--force`, TLS bypass,
                          fix reviewed source                                   type-check bypass

  Python                  `pip check`; verify compatible wheelhouse, venv,      Global `sudo pip`
  dependency/import error settings                                              

  PostgreSQL              `pg_lsclusters`, `systemctl status postgresql`,       Expose 5432
  inactive/refused        `ss -lntp`; DBA checks cluster/config                 

  DB auth denied          Verify role, SCRAM rule order and protected           Password in shell
                          credentials                                           history

  Alembic head/current    `alembic heads`, `history`, `current`; stop and       Edit revision
  mismatch                confirm target                                        table/delete migrations

  Seed script requires    Current source head 0007; do not use it against app   Bypass guard
  0005                    DB                                                    

  Missing settings/key    Check env-file metadata and approved secret injection Print secrets in ticket
  error                                                                         

  FastAPI startup failure `journalctl -u efm-fir-api`; check venv, working dir, Run as root or
                          DB, settings                                          `--reload`

  Port conflict           `ss -lntup`; identify owner and obtain approved port  Kill unknown process;
                                                                                use 8080/8443/443

  Caddy invalid/502       `caddy validate`; check API localhost health and path Overwrite shared config
                          preservation                                          or expose API

  React route 404         Check `try_files {path} /index.html`                  Strip `/api` prefix

  CORS error              Exact approved browser origin or same-origin proxy    Wildcard credentials

  Permission denied       `namei -l`, ownership and group read access           `chmod -R 777`

  OOM/slow                `free -h`, `ps`, `uptime`; reduce test load and       Add workers blindly
                          request capacity review                               

  Disk full               `df -hT`; DBA/admin identifies growth and logs        Delete unknown files or
                                                                                modify LVM blindly

  GlobaLeaks unhealthy    `systemctl is-active globaleaks.service`; stop        Restart/reconfigure
                          EFM-FIR changes and notify owner                      GlobaLeaks
  -----------------------------------------------------------------------------------------------------

Record timestamp, host, service, evidence, action, verification and
approver. Redact all secrets and personal data.

## 22. Security and production readiness

### Verified repository controls

  -----------------------------------------------------------------------
  Area                    Source evidence         Status
  ----------------------- ----------------------- -----------------------
  Password storage        Argon2id                Implemented

  Password strength       12 chars,               Implemented; verify
  helper                  upper/lower/digit       every creation path

  JWT                     HMAC algorithm          Implemented
                          allow-list, issuer and  
                          required claims         

  Token expiry/revocation Configurable expiry and Implemented
                          DB revocation           

  RBAC                    Permission catalog and  Implemented; business
                          role mapping            matrix must be approved

  Audit                   Login and application   Implemented; tamper
                          audit services          resistance is
                                                  infrastructure matter

  Sensitive data          Fernet-derived          Implemented for fields
                          encryption and HMAC     using those services;
                          lookup                  coverage must be tested

  CORS                    Configurable origin     Implemented; configure
                          list                    exact origin

  API docs                Disabled for            Implemented
                          `APP_ENV=production`    

  Health                  Liveness and DB         Implemented
                          readiness               

  Browser token storage   `sessionStorage`        Implemented; remains
                                                  script-accessible
  -----------------------------------------------------------------------

### Unresolved risks / approvals

1.  MFA/SSO was not confirmed in the inspected login implementation.
2.  Login rate limiting was not confirmed in the inspected auth router;
    assess brute-force controls.
3.  `sessionStorage` is accessible to same-origin JavaScript; assess XSS
    and consider a reviewed HttpOnly/Secure/SameSite cookie design.
4.  Audit records are in the same DB; production needs restrictive
    privileges, monitoring, retention and centralized/immutable logging.
5.  No complete versioned encryption/HMAC key rotation process was
    confirmed.
6.  Verify encryption/masking coverage in all APIs, exports, reports and
    logs.
7.  Configure CSP, HSTS when HTTPS, frame/MIME/referrer protections
    through a reviewed web-tier policy.
8.  TLS/DNS/certificate termination is not specified in the supplied
    inventory.
9.  Runtime DB role must not own schema or execute DDL.
10. Define incident/evidence/audit/backup retention and legal-hold
    rules.
11. Verify maker-checker and segregation-of-duties requirements against
    actual workflow and permissions.
12. Test DB and encryption-key recovery together.
13. Python dependencies use ranges; pin and hash a reviewed release set
    before production.
14. Shared hosting with GlobaLeaks, Tor and ClamAV is not recommended
    for production without formal risk acceptance.

### Production transition

Prefer a dedicated production VM or approved platform. Establish
capacity, separate DB architecture where appropriate, HA, monitored
encrypted backups, tested DR, TLS, MFA/SSO, privileged access controls,
central logging, vulnerability management, secret custody, retention,
support ownership and formal change approval. Do not promote UAT data to
production without data-owner approval.

## 23. Final deployment checklist

### Before change

-   [ ] Host identity, OS, IP and architecture reconfirmed.
-   [ ] GlobaLeaks healthy; original 8080/8443 listeners unchanged.
-   [ ] Tor, ClamAV, Auditd, SSH and networking healthy.
-   [ ] CPU/RAM/swap/disk baseline captured.
-   [ ] PostgreSQL and web-tier package sources approved.
-   [ ] Web port, DNS, TLS, firewall and source subnets approved.
-   [ ] Backup owner and restore plan identified.

### Source and release

-   [ ] Exact commit recorded.
-   [ ] Backend entry point and dependencies verified.
-   [ ] Frontend lockfile/build passes.
-   [ ] Python wheelhouse matches target.
-   [ ] Dependency scan and version inventory retained.
-   [ ] Manifest and checksums verified.
-   [ ] No secrets, keys, `.env`, real data, `.git` or `node_modules`.

### Linux / database / app

-   [ ] Dedicated `efmfir` service account, no sudo/SSH.
-   [ ] Release code root-owned; env file root-owned mode 0640.
-   [ ] Dedicated `efm_fir_uat`; migrator and runtime roles separated.
-   [ ] PostgreSQL loopback only; SCRAM verified; 5432 not exposed.
-   [ ] Backup verified; migration SQL reviewed; target DB identity
    confirmed.
-   [ ] Alembic current is 0007.
-   [ ] `seed_uat_data.py` not run against actual app DB.
-   [ ] Reference data and fraud-type codes approved.
-   [ ] Named admin approved and bootstrapped.
-   [ ] Secrets independently generated and recoverable.
-   [ ] FastAPI bound to 127.0.0.1:8000, one worker, no reload.
-   [ ] Web tier and port approved; API path preserved; SPA fallback
    works.
-   [ ] Firewall changes only by network team.

### UAT / production

-   [ ] Synthetic-only UAT data.
-   [ ] Login/logout, token expiry, roles and denial tested.
-   [ ] Incident draft/submit, ID preview, financial validation tested.
-   [ ] Search, reports, audit, historical associations tested.
-   [ ] Encryption, masking and HMAC lookup tested.
-   [ ] Browser deep links and API error handling tested.
-   [ ] Monitoring, backup and restore evidence retained.
-   [ ] GlobaLeaks active and configuration/ports unchanged.
-   [ ] UAT owner acceptance recorded; defects and risks assigned.
-   [ ] Production is a separate approved stage with dedicated capacity,
    security, privacy, TLS, recovery and change sign-off.

## Official references

1.  Ubuntu Server PostgreSQL installation:
    https://ubuntu.com/server/docs/install-and-configure-postgresql/
2.  PostgreSQL documentation: https://www.postgresql.org/docs/
3.  PostgreSQL SCRAM password authentication:
    https://www.postgresql.org/docs/current/auth-password.html
4.  PostgreSQL `pg_dump`:
    https://www.postgresql.org/docs/current/app-pgdump.html
5.  Python virtual environments:
    https://docs.python.org/3/library/venv.html
6.  Python secrets: https://docs.python.org/3/library/secrets.html
7.  Node.js release schedule:
    https://nodejs.org/en/about/previous-releases
8.  npm ci: https://docs.npmjs.com/cli/commands/npm-ci
9.  Vite production build: https://vite.dev/guide/build
10. Caddy reverse proxy:
    https://caddyserver.com/docs/caddyfile/directives/reverse_proxy
11. Caddy file server:
    https://caddyserver.com/docs/caddyfile/directives/file_server
12. Caddy try_files:
    https://caddyserver.com/docs/caddyfile/directives/try_files
13. systemd execution and sandboxing:
    https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html
14. systemd unit files:
    https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html
15. FastAPI deployment: https://fastapi.tiangolo.com/deployment/

### Repository source references (commit `735ef88b81d79f5159bd6d1da10588b6ee432ac9`)

`backend/app/main.py`; `backend/app/core/config.py`;
`backend/app/db/session.py`; `backend/app/services/field_crypto.py`;
`backend/app/core/security.py`; `backend/app/api/auth.py`;
`backend/app/services/auth.py`; `backend/app/core/permissions.py`;
`backend/app/services/rbac.py`; `backend/app/api/incidents.py`;
`backend/app/schemas/incident.py`; `backend/app/api/health.py`;
`backend/alembic.ini`; `backend/migrations/env.py`;
`backend/migrations/versions/0001_initial_schema.py` through
`0007_nullable_historical_import_values.py`;
`backend/scripts/create_admin.py`;
`backend/scripts/seed_reference_data.py`;
`backend/scripts/seed_uat_data.py`; `backend/requirements.txt`;
`frontend/package.json`; `frontend/package-lock.json`;
`frontend/vite.config.ts`; `frontend/src/lib/api.ts`;
`LINUX_DEPLOYMENT_GUIDE.md`; `DEPLOYMENT_READINESS.md` (stale migration
summary; use source migration files).

## Operational handover record

  Field                                       To be completed
  ------------------------------------------- --------------------------------------------
  Change ticket                               `<CHANGE_ID>`
  Application owner / Linux admin / DBA       `<NAMES>`
  Network/security approver / EFM UAT owner   `<NAMES>`
  Approved hostname / listener port           `<FQDN>` / `<PORT>`
  TLS termination point                       `<DETAIL>`
  Backup reference                            `<BACKUP_ID>`
  Source commit                               `735ef88b81d79f5159bd6d1da10588b6ee432ac9`
  Release ID / UAT approval date              `<RELEASE_ID>` / `<DATE>`
  Production approval                         Separate approval required

**End of document.**
