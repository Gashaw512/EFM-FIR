# EFM-FIR COMPLETE LINUX DEPLOYMENT MANUAL
## Ubuntu 24.04 LTS – Offline UAT Deployment and Production Transition Guide

**Document ID:** EFM-FIR-DEP-001  
**Version:** 1.0  
**Revision date:** 25 November 2026  
**Target:** Ubuntu 24.04.5 LTS, x86-64, host `wb-metabase-dashboard`  
**Application:** EFM-FIR  
**Repository:** https://github.com/Gashaw512/EFM-FIR  
**Branch:** `master`  
**Verified source revision:** `1fcb58d740f5f4fc228e300d4c7da01f1d208247`  
**Status:** Proposed operational procedure; not an approval to change the server.

---

# Document control

| Item | Value |
|---|---|
| Document owner | EFM-FIR application owner |
| Technical reviewers | Linux/Infrastructure, DBA, Application Development, Information Security |
| Business reviewers | EFM/Fraud Management and Records owner |
| Target environment | Isolated UAT using synthetic data |
| Intended audience | Application owner and beginner Linux operator working under an authorized change |
| Review trigger | Source revision, dependency, infrastructure, security or deployment design change |

## Important disclaimer

This is an operational deployment guide. It does **not** constitute security, architecture, privacy, regulatory, records-management, business, or production approval. The application repository itself states that production deployment is not approved and records unresolved controls. Use synthetic data only until the bank formally authorizes otherwise.

A change ticket, server owner, DBA, network owner and application owner must approve the relevant operations. Never execute a command merely because it appears in this guide. If the observed server state differs from the stated assumptions, stop and investigate.

# Table of contents

1. Introduction and architecture
2. Prerequisites and preparation
3. Safe inspection of the existing Ubuntu server
4. Repository acquisition and source inspection
5. Offline frontend build
6. Python dependency wheelhouse
7. Release packaging and integrity verification
8. Linux accounts and directories
9. Backend installation
10. PostgreSQL installation and isolation
11. Secrets and environment configuration
12. Alembic migration review and execution
13. First administrator and reference data
14. FastAPI systemd service
15. Frontend hosting and reverse proxy
16. Network access
17. UAT application testing
18. Backup and recovery
19. Maintenance and operations
20. Troubleshooting
21. Production readiness assessment
22. Final deployment checklist
23. References and source-verification record

---

# 1. Introduction and architecture

## 1.1 What is being deployed?

EFM-FIR is the Enterprise Fraud Management Incident Registry. The repository describes a manually reported fraud-incident registry and historical information system. It complements the bank's existing Clari5 platform; it does not monitor transactions, block transactions, or act as a real-time fraud engine.

The current repository describes incident registration and review, historical Excel/CSV import, incident search, entity and victim profiles, indicator lookup, dashboards, reports, user/reference administration and audit history.

## 1.2 Technology explained

| Technology | Simple explanation | Role in EFM-FIR |
|---|---|---|
| Ubuntu Linux | Operating system on the virtual machine | Runs the services |
| Python | Backend programming language | Runs business logic |
| FastAPI | Python web framework | Provides HTTP API endpoints |
| Uvicorn | ASGI server | Runs the FastAPI application |
| PostgreSQL | Relational database | Stores application records |
| SQLAlchemy | Python database toolkit/ORM | Maps Python models to database tables |
| Alembic | Database schema migration tool | Applies reviewed schema changes |
| Psycopg 3 | PostgreSQL driver | Connects Python to PostgreSQL |
| React | Frontend UI library | Displays the application |
| TypeScript | Typed JavaScript | Frontend source language |
| Vite | Frontend build tool | Produces static production files |
| Caddy | Web server/reverse proxy | Serves static files and forwards `/api` |
| systemd | Linux service manager | Starts, stops and monitors FastAPI |
| SHA-256 | Cryptographic hash | Detects file changes during transfer |

## 1.3 Development, UAT and production

- **Development:** used by developers to change code. It may use local databases and development credentials.
- **UAT:** User Acceptance Testing. Authorized users verify workflows using synthetic or otherwise formally approved test data.
- **Production:** live operational use. It requires formal approval, hardened identity and access controls, TLS, backup/recovery, monitoring, support ownership and acceptance of all residual risks.

Never copy development or UAT secrets into production. A successful UAT deployment does not mean production is approved.

## 1.4 Target architecture

```mermaid
flowchart TD
    U[Authorized UAT workstation] -->|HTTP TCP 8080, approved VLAN only| C[Caddy static web server]
    C -->|Static assets| D[React/Vite dist]
    C -->|/api/* loopback proxy| A[FastAPI / Uvicorn]
    A -->|127.0.0.1:8000| P[(Dedicated PostgreSQL)]
    S[systemd] --> A
    E[/etc/efm-fir/runtime.env/] --> A
    R[/opt/efm-fir/releases/] --> D
    R --> A
    M[Metabase existing service] -. remains untouched .-> MB[Existing ports 3000 and 443]
```

Target listener plan:

| Service | Bind address | Port | User network access |
|---|---|---:|---|
| SSH | Existing server configuration | 22 | Existing approved administration only |
| Metabase | Existing configuration | 3000, 443 | Unchanged |
| Caddy / EFM-FIR frontend | Approved interface | 8080 | Only approved UAT VLAN |
| FastAPI | `127.0.0.1` | 8000 | No direct user access |
| PostgreSQL | `127.0.0.1` for local DB | 5432 | No user network access |

The Caddy listener on `8080` is conditional: the port must be checked and the web-server installation and listener approved. No change to port 443 is part of this UAT plan.

## 1.5 Why offline deployment?

The target server reportedly resolves `github.com`, but outbound HTTPS to port 443 times out. Therefore, do not rely on the server downloading code, Python packages, npm packages, Caddy, or PostgreSQL packages.

Build on an approved connected workstation or internal build server. Transfer a reviewed, checksummed artifact through the bank's approved artifact process. The target installs Python dependencies with `--no-index`.

## 1.6 Expected result

At completion, authorized UAT users can browse to:

`http://10.57.10.18:8080`

Caddy serves the compiled React application and forwards `/api/` requests to FastAPI. FastAPI connects to the dedicated `efm_fir_uat` PostgreSQL database. Metabase continues to operate exactly as before.

---

# 2. Prerequisites and preparation

## 2.1 Required approvals

Obtain and record:

1. Change approval for adding the EFM-FIR application to this VM.
2. Approval from the Metabase/server owner confirming resource and port isolation.
3. Linux administrator approval for accounts, directories and packages.
4. DBA approval for PostgreSQL installation, roles, database, backups and migrations.
5. Network approval for TCP 8080 from the UAT VLAN.
6. Security approval for the temporary HTTP UAT design, or a requirement to provide TLS before access.
7. Application owner approval for the exact source revision and release.
8. Business owner approval for synthetic UAT scenarios and reference data.
9. Backup/recovery owner and a tested recovery procedure.
10. A named rollback decision-maker.

If plain HTTP is not accepted by the bank, do not expose the UAT interface over HTTP. Wait for the approved TLS arrangement.

## 2.2 Target host facts supplied for this procedure

These values are supplied as the target-server inspection baseline, not independently measured by this document:

| Property | Supplied value |
|---|---|
| Hostname | `wb-metabase-dashboard` |
| OS | Ubuntu 24.04.5 LTS, `noble` |
| Kernel | Linux 6.8.0-71-generic |
| Architecture | x86-64 |
| CPU | 8 threads |
| RAM | 7.7 GiB |
| Available memory at inspection | Approximately 4.3 GiB |
| Swap | 4 GiB |
| Root disk | 96 GB |
| Free disk | Approximately 83 GB |
| Private IP | `10.57.10.18` |
| Login account | `nguseg` |
| Existing services | Metabase systemd service |
| Existing ports | 22, 3000, 443 |
| Python | 3.12.3 |
| Git | 2.43.0 |
| Node/npm | Not installed |
| PostgreSQL server/client | Not installed/registered |
| Nginx/Apache | Not installed |
| UFW | Inactive |
| GitHub outbound HTTPS | Times out |

Re-check every value before deployment. Do not infer that Caddy or port 8080 is unused.

## 2.3 Dependency matrix

| Dependency | Application requirement / evidence | Target action |
|---|---|---|
| Python | Repository says Python 3.11+; target has 3.12.3 | Use target Python 3.12 |
| Python packages | `backend/requirements.txt` | Build compatible wheels |
| Node.js/npm | Frontend package scripts use npm | Install approved LTS on build host only |
| PostgreSQL | `DATABASE_SETUP.md` says PostgreSQL 14+ | Use approved Ubuntu 24.04 package |
| PostgreSQL driver | `psycopg[binary]>=3.2,<4.0` | Included in wheelhouse |
| Caddy | Recommended in existing deployment guide | Check existing state and approval first |
| Git | Needed on build computer, not target | Existing target Git is not a reason to clone |
| TLS certificate | Not required for isolated HTTP UAT only if bank approves | Required for production |
| DNS | Not required for IP-only UAT | Bank DNS for production |
| Secret storage | Required for JWT, field encryption, HMAC and DB | Approved secret provisioning |

The repository's `requirements.txt` contains version ranges, not a fully pinned Python lockfile. The exact selected package versions must be recorded in the release manifest and scanned/approved. The requirements currently include `pytest` and `httpx`; do not silently invent a production-only requirements file. A reviewed source change can separate test dependencies in a later release.

## 2.4 Resource considerations

Metabase reportedly consumes about 2.6 GB RSS on a VM with 7.7 GiB RAM. Start EFM-FIR with one Uvicorn worker. Do not size workers using CPU count alone. Measure memory under realistic synthetic UAT load before increasing workers. Leave sufficient memory for the operating system, PostgreSQL, Caddy and Metabase.

Do not change Metabase JVM memory settings as part of this deployment.

---

# 3. Inspect the existing Ubuntu server

## 3.1 General rules

**Where:** target server, SSH session as `nguseg`.  
**Privilege:** the commands below are read-only and do not require `sudo`, except where stated.  
**Objective:** capture a baseline before changing anything.

Save the output in the approved change record. Do not publish host details outside approved channels.

### Step 1 — OS and kernel

```bash
hostnamectl
cat /etc/os-release
uname -a
uname -m
```

Expected: hostname `wb-metabase-dashboard`, Ubuntu 24.04 / `noble`, architecture `x86_64`. Stop if this is a different host or release.

### Step 2 — CPU, memory and swap

```bash
lscpu
free -h
swapon --show
```

`lscpu` reports processors; `free -h` reports memory in readable units; `swapon` lists swap devices. Confirm the current values rather than relying on this document's baseline.

### Step 3 — Disk and filesystem

```bash
df -hT
lsblk -o NAME,SIZE,FSTYPE,MOUNTPOINTS
```

Confirm that `/opt`, `/etc`, `/var` and `/` have adequate free space. Do not repartition or resize a disk for this deployment without a separate approved change.

### Step 4 — Services and ports

```bash
systemctl --type=service --state=running --no-pager
sudo ss -ltnp
```

The second command uses `sudo` to show process details for listeners. Record all listeners. Expected existing ports include 22, 3000 and 443. **If 8080 is already listening, stop. Do not kill the process.**

### Step 5 — Metabase status (read-only)

```bash
systemctl status metabase.service --no-pager
systemctl show metabase.service -p ActiveState -p SubState -p MainPID
```

Expected: `active` / `running`, with the known Metabase process. Do not restart, reload, disable, edit or stop this service.

### Step 6 — PostgreSQL presence

```bash
command -v psql || true
command -v postgres || true
systemctl list-unit-files 'postgresql*' --no-pager
systemctl status postgresql --no-pager
```

A missing command or unit is consistent with the supplied baseline. If PostgreSQL is present, do not install a second instance or assume it is unused. Ask the DBA to identify it.

### Step 7 — Web server presence

```bash
command -v caddy || true
command -v nginx || true
command -v apache2 || true
systemctl list-unit-files 'caddy*' 'nginx*' 'apache2*' --no-pager
```

If Caddy is already installed or running, its owner must review its configuration and listener ownership. Do not overwrite `/etc/caddy/Caddyfile`.

### Step 8 — Routes, addresses and DNS

```bash
ip -brief address
ip route
getent hosts github.com
```

Do not change the default route, interface address, DNS resolver or network configuration.

### Step 9 — Outbound connectivity

```bash
timeout 10 curl -I https://github.com
timeout 10 curl -I https://pypi.org
timeout 10 curl -I https://registry.npmjs.org
```

A timeout indicates the target cannot use that destination in the current network path. It does not justify bypassing bank network controls. Use the offline artifact process.

### Step 10 — Confirm port 8080

```bash
sudo ss -ltnp '( sport = :8080 )'
```

No output means no listener was found at the instant of inspection. It does not constitute approval to use the port. Obtain network/server-owner approval and repeat the check immediately before Caddy configuration.

### Step 11 — UFW status (read-only)

```bash
sudo ufw status verbose
```

If inactive, leave it inactive. Do not enable UFW or create firewall rules without the network/security owner. Other network controls may exist outside UFW.

## 3.2 Stop conditions

Stop deployment if:
- the hostname/IP differs;
- Metabase is unhealthy or unexpectedly changed;
- an unknown process owns 8080;
- another PostgreSQL or web server is discovered;
- the root filesystem lacks capacity;
- the server owner cannot confirm the approved change window;
- package repositories or package signatures cannot be verified.

---

# 4. Inspect and download the GitHub repository

## 4.1 Verified repository structure

The inspected source tree includes:

```text
EFM-FIR/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── db/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── main.py
│   ├── migrations/
│   │   └── versions/
│   ├── scripts/
│   │   ├── create_admin.py
│   │   ├── seed_reference_data.py
│   │   └── seed_uat_data.py
│   ├── tests/
│   ├── .env.example
│   ├── alembic.ini
│   └── requirements.txt
├── frontend/
│   ├── src/
│   ├── package.json
│   ├── package-lock.json
│   ├── vite.config.ts
│   └── index.html
├── LINUX_DEPLOYMENT_GUIDE.md
├── DATABASE_SETUP.md
├── DEPLOYMENT_READINESS.md
├── UAT_TEST_PLAN.md
└── README.md
```

The tree above is a useful deployment view, not a complete file listing. Use the exact release tree and checksum as the final authority.

## 4.2 Windows build workstation

Use an organization-approved Windows workstation with access to the repository and approved package sources.

1. Open `https://github.com/Gashaw512/EFM-FIR`.
2. Confirm branch `master`.
3. Download the ZIP from the GitHub Code menu, or use Git if installed.
4. Extract to a clean working folder such as `C:\Build\EFM-FIR`.
5. Open PowerShell in that directory.

Git option:

```powershell
git clone --branch master --single-branch https://github.com/Gashaw512/EFM-FIR.git
Set-Location .\EFM-FIR
git rev-parse HEAD
git status --short
```

Expected revision must be recorded. For the source inspected for this manual it was `1fcb58d740f5f4fc228e300d4c7da01f1d208247`; if `HEAD` differs, this manual's application-specific verification must be repeated.

ZIP option: record the downloaded ZIP's source branch/commit from GitHub and calculate a hash. ZIP downloads do not provide a local `.git` history.

## 4.3 Linux build workstation

```bash
git clone --branch master --single-branch https://github.com/Gashaw512/EFM-FIR.git
cd EFM-FIR
git rev-parse HEAD
git status --short
```

Do not build from a working tree containing unreviewed edits.

## 4.4 Inspect project files

Linux commands:

```bash
find backend -maxdepth 3 -type f -print | sort
find frontend -maxdepth 3 -type f -print | sort
cat backend/requirements.txt
cat frontend/package.json
test -f frontend/package-lock.json && echo "npm lockfile present"
find backend/migrations/versions -maxdepth 1 -type f -name '*.py' -print | sort
```

Windows PowerShell equivalents:

```powershell
Get-ChildItem .\backend -Recurse -File
Get-Content .\backend\requirements.txt
Get-Content .\frontend\package.json
Get-ChildItem .\backend\migrations\versions -Filter *.py
```

Confirmed backend requirements at the inspected revision:

```text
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

The frontend package scripts are:

```json
{
  "dev": "vite",
  "build": "tsc -b && vite build",
  "preview": "vite preview"
}
```

Do not run `npm run dev` on the UAT server. Do not publish Vite's port 5173.

## 4.5 Repository access unavailable

If GitHub cannot be reached from the approved build workstation, request an approved source ZIP or source bundle from the repository owner. Verify its commit ID, origin, checksum and approval. Do not substitute a random copy from a personal device.

---

# 5. Prepare the offline frontend build

## 5.1 Build requirements

The frontend uses React 18, TypeScript and Vite. The `package-lock.json` exists and must be used. `npm ci` installs the exact dependency tree represented by that lockfile. Use an organization-approved Node.js LTS version compatible with the lockfile and build. Record the exact Node and npm versions; do not assume an arbitrary Node version.

Node.js is required on the build computer, not on the target server. As of 25 November 2026, the official Node.js release schedule lists Node.js 26 as Active LTS and Node.js 24 as Maintenance LTS. Prefer the bank-approved supported LTS line; because this repository does not declare a Node `engines` constraint, prove compatibility by running the lockfile-based build and record the exact Node/npm versions. Do not use an Alpha or Current-only release for the approved build.

## 5.2 Install Node.js

Use the organization's approved software distribution, internal mirror or signed installer. Do not install from an unapproved download site.

Verify:

```bash
node --version
npm --version
```

PowerShell:

```powershell
node --version
npm --version
```

If either command is missing, stop and have the workstation administrator install the approved runtime.

## 5.3 Build using the lockfile

Linux:

```bash
cd EFM-FIR/frontend
npm ci
VITE_API_BASE_URL=/api npm run build
```

PowerShell:

```powershell
Set-Location .\EFM-FIR\frontend
npm ci
$env:VITE_API_BASE_URL = "/api"
npm run build
Remove-Item Env:VITE_API_BASE_URL
```

`VITE_API_BASE_URL` is a build-time frontend variable. The source `frontend/src/lib/api.ts` defaults to `/api` if the variable is absent. The explicit setting documents the intended same-origin route.

The actual build script performs TypeScript project compilation and then `vite build`.

## 5.4 Verify output

```bash
test -f dist/index.html && echo "Frontend entry file exists"
find dist -maxdepth 2 -type f -print | sort | head -50
```

Expected: `dist/index.html` and generated JavaScript/CSS assets.

If build fails, do not copy a partial `dist` folder. Read the first TypeScript/Vite error, correct it in source control, repeat `npm ci` and build, then review the diff. Do not use `npm install` to silently rewrite the lockfile.

## 5.5 Frontend API behavior

The API client uses Axios with `baseURL: import.meta.env.VITE_API_BASE_URL ?? "/api"` and a 15-second timeout. It stores the bearer token in browser `sessionStorage` under `efm_fir_token`. This is a known security consideration for production readiness (Chapter 21).

The Vite development proxy target is `VITE_DEV_API_TARGET` or `http://localhost:8000`; it is for development only. The deployed application must use the Caddy `/api` reverse proxy.

---

# 6. Prepare the Python dependency wheelhouse

## 6.1 What is a wheel?

A Python wheel (`.whl`) is a prebuilt package file. A wheelhouse is a directory containing the package files needed to install an application without contacting the public internet.

The target is Ubuntu 24.04, Python 3.12 and x86-64. Build wheels on a compatible Linux environment, ideally Ubuntu 24.04 with Python 3.12 and the same CPU architecture. A Windows computer must not be used to create Linux binary wheels for this target.

## 6.2 Prepare a compatible build environment

On the approved Ubuntu build host:

```bash
python3 --version
python3 -m pip --version
uname -m
```

Expected: Python 3.12.x and `x86_64`. If the build host differs, use an approved compatible Linux builder. Do not assume that a Windows-built wheelhouse is compatible.

## 6.3 Create wheelhouse

From the repository root:

```bash
mkdir -p release/python-wheelhouse
python3 -m pip download \
  --only-binary=:all: \
  --dest release/python-wheelhouse \
  -r backend/requirements.txt
```

This downloads wheels only. If pip reports that a dependency has no compatible wheel, stop. Do not silently fall back to downloading source distributions or compile arbitrary code on the restricted target. Have the build owner assess the package, build prerequisites, provenance and approval.

## 6.4 Record selected versions

```bash
python3 -m pip freeze > release/PYTHON-DEPENDENCIES.txt
python3 --version > release/PYTHON-VERSION.txt
```

For a clean and accurate freeze, create a temporary build virtual environment and install the requirements from the approved package source before recording:

```bash
python3 -m venv .build-venv
.build-venv/bin/python -m pip install -r backend/requirements.txt
.build-venv/bin/python -m pip freeze > release/PYTHON-DEPENDENCIES.txt
```

Record the package source/mirror, scan report and approval reference. `requirements.txt` uses version ranges; the freeze file records the concrete selected versions for this release.

## 6.5 Offline build host alternative

If the build computer has no internet:
- use the bank's internal PyPI mirror and npm registry;
- or import an approved, complete Python wheelhouse and npm cache from the approved artifact service;
- run `npm ci --offline` only after the required package cache is populated and tested;
- use the same Linux/Python/architecture compatibility rules;
- retain source provenance and scan evidence.

Do not use random USB media or unapproved package mirrors.

---

# 7. Package and verify the release

## 7.1 Release layout

Create a release directory on the build computer:

```text
release/
├── backend/
│   ├── app/
│   ├── migrations/
│   ├── scripts/
│   ├── alembic.ini
│   └── requirements.txt
├── frontend/
│   └── dist/
├── python-wheelhouse/
├── RELEASE-MANIFEST.txt
├── PYTHON-DEPENDENCIES.txt
├── PYTHON-VERSION.txt
└── SHA256SUMS
```

Do not include `.env`, `.env.uat`, secrets, private keys, databases, real banking records, `.git`, `node_modules`, caches, local virtual environments, test output containing sensitive information or unreviewed local files.

## 7.2 Copy only approved source

From repository root, on Linux:

```bash
mkdir -p release/backend release/frontend
cp -a backend/app release/backend/
cp -a backend/migrations release/backend/
cp -a backend/scripts release/backend/
cp backend/alembic.ini backend/requirements.txt release/backend/
cp -a frontend/dist release/frontend/
```

Inspect the scripts directory before packaging. Include only scripts reviewed and approved for deployment. Do not package tests unless explicitly required and approved.

## 7.3 Migration graph verification

In the build virtual environment, with a safe isolated build database configuration if Alembic requires one:

```bash
cd release/backend
/path/to/build-venv/bin/alembic heads
```

The inspected repository contains revisions `0001` through `0007`; the current source tree includes `0007_nullable_historical_import_values.py`. Verify actual `alembic heads` output from the exact release rather than relying on this document.

The target database revision is a separate fact and must be checked read-only before migration.

## 7.4 Manifest template

Create `release/RELEASE-MANIFEST.txt` and fill every value:

```text
Application: EFM-FIR
Release ID: <approved-release-id>
Repository: https://github.com/Gashaw512/EFM-FIR
Branch: master
Source commit: <full-commit-sha>
Build date UTC: <timestamp>
Build host OS: <distribution-and-version>
Build architecture: x86_64
Python build version: <exact-version>
Node version: <exact-version>
npm version: <exact-version>
Frontend command: npm ci; VITE_API_BASE_URL=/api npm run build
Frontend output: frontend/dist
Backend requirements: backend/requirements.txt
Python selected packages: PYTHON-DEPENDENCIES.txt
Alembic heads: <actual-output>
Security scan reference: <approved-report-id>
Dependency approval: <approved-ticket-or-reference>
Artifact approval: <approved-ticket-or-reference>
```

Never place secret values in this file.

## 7.5 Checksum creation

From the directory containing `release/`:

```bash
cd release
find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
sha256sum -c SHA256SUMS
```

Expected: every listed file reports `OK`.

The checksum file must not hash itself. After any file change, regenerate the checksum file.

## 7.6 Transfer

Transfer the archive using the bank-approved artifact repository or controlled file-transfer process. Record sender, recipient, timestamp, release ID, source commit and approval ticket. Do not use an unapproved USB drive, personal cloud storage or personal email.

On the target, verify the transferred archive itself first if the transfer process provides a separate archive checksum. Extract the archive as the unprivileged staging account into a new empty staging directory, inspect its contents, and then verify the manifest inside the extracted release directory:

```bash
mkdir -p "$HOME/efm-fir-staging"
tar -tzf /approved/transfer/location/<RELEASE_ARCHIVE>.tar.gz | head -50
# After confirming the archive layout, extract as the staging account:
tar -xzf /approved/transfer/location/<RELEASE_ARCHIVE>.tar.gz -C "$HOME/efm-fir-staging"
cd "$HOME/efm-fir-staging/release"
sha256sum -c SHA256SUMS
```

Replace the example `release` subdirectory with the actual archive layout shown by `tar -tzf`. Do not extract an unverified archive as root. If any file reports `FAILED`, stop. Do not deploy the bundle.

---

# 8. Prepare Ubuntu directories and Linux accounts

## 8.1 Create the service account

**Where:** target Ubuntu server.  
**Privilege:** `sudo`; requires Linux administrator approval.

First confirm the account does not already exist:

```bash
getent passwd efmfir
getent group efmfir
```

If either exists, stop and ask the administrator to identify it. Do not overwrite an existing account.

For an approved new account:

```bash
sudo adduser --system --group --home /var/lib/efm-fir --no-create-home --shell /usr/sbin/nologin efmfir
```

This creates a non-interactive service identity. It is not a human login account.

Verify:

```bash
getent passwd efmfir
id efmfir
```

## 8.2 Create directories

```bash
sudo install -d -o root -g root -m 0755 /opt/efm-fir
sudo install -d -o root -g root -m 0755 /opt/efm-fir/releases
sudo install -d -o root -g efmfir -m 0750 /etc/efm-fir
sudo install -d -o efmfir -g efmfir -m 0750 /var/lib/efm-fir
sudo install -d -o root -g root -m 0755 /var/log/efm-fir
```

The application currently does not require local uploaded-file storage as part of this deployment pattern. Do not invent a writable upload directory.

## 8.3 Copy and extract release

Use a new release identifier approved in the manifest. Example placeholder: `<RELEASE_ID>`.

```bash
sudo install -d -o root -g root -m 0755 /opt/efm-fir/releases/<RELEASE_ID>
sudo tar -xzf /approved/transfer/location/<RELEASE_ARCHIVE>.tar.gz \
  -C /opt/efm-fir/releases/<RELEASE_ID>
```

The archive layout must be checked before extraction. If it creates an unexpected nested directory, stop and adjust the extraction command based on the actual archive listing. Do not blindly extract an untrusted archive as root.

## 8.4 Permissions

Release code and static assets should be root-owned and readable, not writable, by the service account:

```bash
sudo chown -R root:root /opt/efm-fir/releases/<RELEASE_ID>
sudo find /opt/efm-fir/releases/<RELEASE_ID> -type d -exec chmod 0755 {} \;
sudo find /opt/efm-fir/releases/<RELEASE_ID> -type f -exec chmod 0644 {} \;
```

Do not apply these permissions to a virtual environment after it is created if executable bits are needed. Create the virtual environment after setting source permissions, then protect it as executable/read-only for the service account.

## 8.5 Current release symlink

Only after the release has passed verification:

```bash
sudo ln -s /opt/efm-fir/releases/<RELEASE_ID> /opt/efm-fir/current
```

If `/opt/efm-fir/current` already exists, do not overwrite it. Inspect it and use the controlled release-switch procedure in Chapter 19. Keep the previous release for rollback.

---

# 9. Install backend dependencies

## 9.1 Create virtual environment

```bash
sudo python3 -m venv /opt/efm-fir/releases/<RELEASE_ID>/backend/.venv
```

The virtual environment isolates Python packages for this release. It prevents EFM-FIR dependencies from being installed into Ubuntu's system Python or Metabase's Java environment.

If `python3-venv` is missing, stop and obtain the approved Ubuntu package through the offline OS repository process.

## 9.2 Install only from the wheelhouse

```bash
sudo /opt/efm-fir/releases/<RELEASE_ID>/backend/.venv/bin/python -m pip install \
  --no-index \
  --find-links /opt/efm-fir/releases/<RELEASE_ID>/python-wheelhouse \
  -r /opt/efm-fir/releases/<RELEASE_ID>/backend/requirements.txt
```

This prohibits pip from using public package indexes. If a dependency is missing, stop and rebuild/approve the artifact. Do not remove `--no-index`.

## 9.3 Compile and import checks

```bash
sudo -u efmfir /opt/efm-fir/releases/<RELEASE_ID>/backend/.venv/bin/python \
  -m compileall -q \
  /opt/efm-fir/releases/<RELEASE_ID>/backend/app \
  /opt/efm-fir/releases/<RELEASE_ID>/backend/migrations \
  /opt/efm-fir/releases/<RELEASE_ID>/backend/scripts
```

A successful compile produces no output and returns exit status 0.

Verify package versions:

```bash
sudo -u efmfir /opt/efm-fir/releases/<RELEASE_ID>/backend/.venv/bin/python -m pip check
sudo -u efmfir /opt/efm-fir/releases/<RELEASE_ID>/backend/.venv/bin/python -m pip freeze
```

Review output for dependency conflicts and compare with the approved manifest.

Do not start FastAPI yet; the database and environment configuration must be ready.

---

# 10. Install and configure PostgreSQL

## 10.1 PostgreSQL concepts

- **PostgreSQL server:** database engine that stores data and listens for client connections.
- **PostgreSQL client (`psql`):** command-line program used to administer/query a server.
- **Database role:** identity used to connect and perform database actions.
- **Database owner:** role with ownership rights over a database.
- **Schema:** namespace inside a database containing tables and other objects.
- **Migration role:** can apply schema changes.
- **Runtime role:** application login with only the data access it needs.

The application uses SQLAlchemy and Psycopg 3. The repository's `DATABASE_SETUP.md` says PostgreSQL 14 or newer. Ubuntu 24.04's configured package source determines the available version; verify it rather than assuming.

## 10.2 Check package source before installation

```bash
apt-cache policy postgresql postgresql-client
apt-cache policy postgresql-16
```

Do not add an external PostgreSQL repository. Use the approved Ubuntu 24.04 package repository or signed offline packages. The exact package version must be approved and recorded.

## 10.3 Install PostgreSQL

Only after DBA approval and package-source verification:

```bash
sudo apt install postgresql postgresql-client
```

If the server is offline, use the bank's approved offline APT mirror or signed package bundle with all dependencies. Do not run `apt update` against unapproved public repositories.

Verify:

```bash
psql --version
systemctl status postgresql --no-pager
pg_lsclusters
```

Expected: PostgreSQL client version and an active cluster. If a cluster is already present, stop and ask the DBA to confirm ownership before creating databases.

## 10.4 Local-only listening

For this single-host UAT design, PostgreSQL should listen only on loopback. Ask the DBA to inspect:

```bash
sudo -u postgres psql -Atc "SHOW listen_addresses;"
sudo -u postgres psql -Atc "SHOW port;"
sudo -u postgres psql -Atc "SHOW password_encryption;"
```

Expected target: loopback-only address (commonly `localhost`), port 5432, password encryption `scram-sha-256`.

Do not edit `postgresql.conf` or `pg_hba.conf` without DBA approval. Never open port 5432 to user networks.

## 10.5 Create roles and database

This is for a **new, empty, approved EFM-FIR UAT database only**. Do not execute if a database named `efm_fir_uat` already exists. First check:

```bash
sudo -u postgres psql -l
```

If the database or either role exists, stop and have the DBA inspect it. Do not drop or recreate it.

Start an administrative session:

```bash
sudo -u postgres psql
```

Within `psql`, use:

```sql
SET password_encryption = 'scram-sha-256';

CREATE ROLE efmfir_migrator LOGIN;
CREATE ROLE efmfir_app LOGIN;

\password efmfir_migrator
\password efmfir_app

CREATE DATABASE efm_fir_uat
    OWNER efmfir_migrator
    ENCODING 'UTF8';

\connect efm_fir_uat

ALTER SCHEMA public OWNER TO efmfir_migrator;

REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT CONNECT ON DATABASE efm_fir_uat TO efmfir_app;
GRANT USAGE ON SCHEMA public TO efmfir_app;

\q
```

The `\password` commands prompt securely and avoid placing the password in SQL text or shell history. Use different strong credentials for the two roles. Store them only in the approved secret store. If database creation fails partway, stop and ask the DBA to inspect the result; do not blindly rerun commands.

## 10.6 Grant runtime data privileges after migrations

After the schema has been created by the migration role, the DBA should apply the following grants in the `efm_fir_uat` database:

```sql
GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA public
TO efmfir_app;

GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA public
TO efmfir_app;

ALTER DEFAULT PRIVILEGES FOR ROLE efmfir_migrator IN SCHEMA public
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO efmfir_app;

ALTER DEFAULT PRIVILEGES FOR ROLE efmfir_migrator IN SCHEMA public
GRANT USAGE, SELECT ON SEQUENCES TO efmfir_app;
```

These are data privileges, not schema ownership. Confirm the application's actual operations and reduce privileges further if possible. The runtime account must not own the schema and must not have `CREATE`, `ALTER` or `DROP` privileges.

The migration role is used only for controlled migration tasks. Do not put its password in the systemd runtime environment.

## 10.7 Verify role and database identity

```bash
sudo -u postgres psql -d efm_fir_uat -c \
"SELECT current_database(), current_user, inet_server_addr(), inet_server_port();"

sudo -u postgres psql -d efm_fir_uat -c \
"SELECT rolname, rolsuper, rolcreatedb, rolcreaterole FROM pg_roles WHERE rolname IN ('efmfir_app','efmfir_migrator');"
```

Confirm neither application role is a superuser. Record database owner and grants.

## 10.8 Database backup before migration

Before the first migration, establish the bank-approved backup method. A basic logical backup example is in Chapter 18. The DBA must verify the backup file and restore path before approving a migration.

---

# 11. Configure secrets and environment variables

## 11.1 Actual configuration variables

The source of truth is `backend/app/core/config.py`, `.env.example`, `security.py`, and `field_crypto.py`.

| Variable | Required / default behavior | Handling |
|---|---|---|
| `APP_NAME` | Defaults to `EFM-FIR` | Non-secret |
| `APP_ENV` | Defaults to `development` | Set to `production` for deployed UAT to disable interactive docs |
| `DATABASE_URL` | Required | Runtime role URL only |
| `JWT_SECRET` | Defaults empty; token creation requires at least 32 characters | High-entropy secret |
| `JWT_ALGORITHM` | Defaults `HS256`; code allows HS256/HS384/HS512 | Keep approved value, normally HS256 |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Defaults 30 | Align with approved UAT session policy |
| `FIELD_ENCRYPTION_KEY` | Must be non-placeholder and at least 32 UTF-8 bytes | Stable secret; protect recovery copy |
| `HMAC_LOOKUP_KEY` | Must be different, non-placeholder and at least 32 UTF-8 bytes | Stable separate secret; protect recovery copy |
| `INCIDENT_ID_PREFIX` | Defaults `EFM-FRD` | Confirm approved convention |
| `INCIDENT_ID_SEQ_DIGITS` | Defaults 6 | Confirm approved convention |
| `CORS_ORIGINS` | Defaults `http://localhost:5173` | Set exact UAT origin |
| `EFM_ADMIN_PASSWORD` | Bootstrap script only, optional | Prefer interactive prompt; do not persist |
| `UAT_DATABASE_URL` | Synthetic seed script only | Script-specific; current script has a revision mismatch |
| `TEST_DATABASE_URL` | Test suite only, process environment | Destructive test target; never point to UAT or production |

Frontend build variables:
- `VITE_API_BASE_URL`: defaults to `/api` in the API client; set to `/api` during build.
- `VITE_DEV_API_TARGET`: Vite development proxy only; not needed in production.

## 11.2 Generate secrets securely

Use the approved enterprise secret manager where available. If the bank explicitly authorizes local generation on a trusted administration workstation, the following Python command prints random values to the terminal; do not run it in a recorded terminal or screen-sharing session:

```bash
python3 -c 'import secrets; print(secrets.token_urlsafe(48))'
```

Generate independent values for JWT, field encryption and HMAC. Never reuse one key for another purpose. The application requires field and HMAC keys to contain at least 32 UTF-8 bytes. `JWT_SECRET` must contain at least 32 characters.

The field encryption implementation derives a Fernet-compatible key from SHA-256 of the configured raw UTF-8 key. Do not replace it with an arbitrary Fernet key format without a source-code change and test.

## 11.3 Database URL encoding

The URL form is:

```text
postgresql+psycopg://<username>:<url-encoded-password>@localhost:5432/efm_fir_uat
```

Characters such as `@`, `:`, `/`, `#` and `?` must be percent-encoded if included in a URL credential. Use a vetted URL encoder in a secure workstation or secret manager. Do not paste the password into a public online encoder. Do not display the final URL in terminal output or logs.

## 11.4 Create runtime environment file

The bank-approved secret provisioning process should create `/etc/efm-fir/runtime.env`. Do not place real secrets in a manual, Git, ticket, chat or command history.

Non-secret values should resemble:

```text
APP_NAME=EFM-FIR
APP_ENV=production
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
INCIDENT_ID_PREFIX=<APPROVED_PREFIX>
INCIDENT_ID_SEQ_DIGITS=<APPROVED_DIGITS>
CORS_ORIGINS=http://10.57.10.18:8080
```

The secret manager must inject the actual `DATABASE_URL`, `JWT_SECRET`, `FIELD_ENCRYPTION_KEY` and `HMAC_LOOKUP_KEY` securely.

Set ownership and permissions:

```bash
sudo chown root:efmfir /etc/efm-fir/runtime.env
sudo chmod 0640 /etc/efm-fir/runtime.env
sudo stat -c '%U %G %a %n' /etc/efm-fir/runtime.env
```

Expected owner `root`, group `efmfir`, mode `640`. Do not `cat` or print this file during verification.

## 11.5 Key continuity

The field encryption key is required to decrypt protected fields. The HMAC key is required to match exact protected identifiers. Changing or losing either key can break existing data access or matching. The current application does not implement a key-version/rotation workflow. Back up the keys through the approved secret recovery process and test recovery before any rotation.

UAT keys must never be reused in production.

---

# 12. Review and execute Alembic migrations

## 12.1 What Alembic does

Alembic records database schema versions in `alembic_version`. A migration changes tables, columns, constraints or indexes. Application startup does not automatically run migrations; keep it that way.

## 12.2 Current source graph

The inspected source tree contains:

```text
0001_initial_schema.py
0002_auth_and_dashboard_support.py
0003_incident_severity_control_gap.py
0004_admin_incident_oversight_permission.py
0005_historical_intelligence.py
0006_type_coded_incident_references.py
0007_nullable_historical_import_values.py
```

The source's current latest migration is `0007`, but always verify `alembic heads` from the exact release. A target database's current revision is not necessarily the same.

Revision 0001 is a frozen forward-only baseline; 0005, 0006 and 0007 also reject downgrade. Do not use `alembic downgrade` as a rollback plan.

## 12.3 Securely inject migration credentials

Do not store migration credentials in `runtime.env`. Use the bank-approved secret tool to create a temporary root-owned file such as `/run/efm-fir-migration.env`, mode `0600`, containing only the migration `DATABASE_URL`.

The exact secret-injection command depends on the bank's vault. Do not invent one or place a password in a command argument.

Verify file metadata without printing content:

```bash
sudo stat -c '%U %G %a %n' /run/efm-fir-migration.env
```

Expected: root-owned and mode 600.

## 12.4 Check migration heads and current target

```bash
sudo bash -c 'set -e; set -a; . /run/efm-fir-migration.env; set +a; cd /opt/efm-fir/current/backend; .venv/bin/alembic heads; .venv/bin/alembic current'
```

The command reads the protected environment file and runs Alembic from the deployed backend directory. It does not apply a migration.

Before proceeding, confirm the database identity independently with the DBA. If the current revision is unexpected, there are multiple heads, the database is not empty when expected, or the URL points to the wrong database, stop.

## 12.5 Review SQL before execution

For an approved empty UAT database, the DBA and application owner must review the migrations and the SQL they generate. Alembic supports SQL preview for migrations; use the exact current revision and review output in a controlled environment. Offline SQL generation may require an environment URL and does not prove the SQL will execute successfully on the target.

Review every migration for destructive operations, data transformations, lock impact, nullability changes, indexes and constraints. The current `0007` relaxes nullability for historical import fields; `0006` adds type codes and registration idempotency fields.

## 12.6 Backup and apply

Take and verify a database backup first. Only during the approved change window:

```bash
sudo bash -c 'set -e; set -a; . /run/efm-fir-migration.env; set +a; cd /opt/efm-fir/current/backend; .venv/bin/alembic upgrade head'
```

Then:

```bash
sudo bash -c 'set -e; set -a; . /run/efm-fir-migration.env; set +a; cd /opt/efm-fir/current/backend; .venv/bin/alembic current'
```

Expected current revision must match the release's verified head.

Remove the temporary migration file after use through the approved process:

```bash
sudo rm -f /run/efm-fir-migration.env
```

Do not run migration commands on an unknown database. Never run automated tests against this database.

---

# 13. Configure the first administrator and reference data

## 13.1 Reference data script

`backend/scripts/seed_reference_data.py` seeds fraud types, incident sources, statuses, roles and role-permission links. It is designed to be idempotent, but the source comments say branches and reporting channels must be supplied by the bank. It also includes default labels and a placeholder incident ID format.

Before running:
1. obtain business-owner approval for each reference value;
2. confirm the incident ID convention;
3. confirm the target is the new EFM-FIR UAT database;
4. confirm the script behavior against the exact release;
5. record the approval.

Do not assume the default seed values are approved bank reference data.

## 13.2 Synthetic UAT seed script incompatibility

**Do not run `backend/scripts/seed_uat_data.py` from the inspected source revision as-is.**

The script checks that the database's `alembic_version` is exactly `0005`. The current repository contains migrations `0006` and `0007`. Therefore, after applying the current head, the script will refuse to proceed. Its exact-revision guard is stale.

Do not bypass the guard, edit the database version table, downgrade, or run the script against a different schema. The safe options are:
- correct the script in source control to validate the intended current revision and test its guard in an isolated disposable database, then release a new reviewed commit; or
- create synthetic records manually through the approved UAT user interface after the app is working.

The seed script also requires a local database whose name includes `uat` or `test`, distinct from configured `DATABASE_URL`, and UAT-only encryption/HMAC keys. These safeguards must not be weakened.

## 13.3 Create the first System Administrator

The actual script is `backend/scripts/create_admin.py`.

It requires:
- `--username`
- `--full-name`
- optional `--email`

The script prompts twice for the password without echo if `EFM_ADMIN_PASSWORD` is not set. It validates a minimum 12-character password with upper- and lower-case letters and at least one digit. It refuses to create another active System Administrator unless `--allow-additional` is supplied.

Use a named, approved administrator identity. Do not invent a username or password.

With runtime DB settings loaded from the protected file:

```bash
sudo -u efmfir bash -c 'set -a; . /etc/efm-fir/runtime.env; set +a; cd /opt/efm-fir/current/backend; exec .venv/bin/python -m scripts.create_admin --username <approved-username> --full-name "<approved full name>"'
```

Replace placeholders before execution. The command prompts for the password twice. Do not set `EFM_ADMIN_PASSWORD` in a command line or shell history.

Verify that the script reports successful creation. If it says an active administrator already exists, stop and use the approved user-administration process; do not add `--allow-additional` merely to get past the message.

---

# 14. Configure FastAPI with systemd

## 14.1 Why systemd?

systemd manages Linux background services. It starts FastAPI at boot, restarts it after an unexpected failure and captures service logs.

## 14.2 Create the service file

First confirm the path and release exist:

```bash
test -x /opt/efm-fir/current/backend/.venv/bin/uvicorn && echo "Uvicorn found"
test -f /etc/efm-fir/runtime.env && echo "Runtime environment file exists"
```

Create `/etc/systemd/system/efm-fir-api.service` using an approved editor:

```bash
sudo nano /etc/systemd/system/efm-fir-api.service
```

Complete file:

```ini
[Unit]
Description=EFM-FIR FastAPI service
After=network-online.target postgresql.service
Wants=network-online.target

[Service]
Type=simple
User=efmfir
Group=efmfir
WorkingDirectory=/opt/efm-fir/current/backend
EnvironmentFile=/etc/efm-fir/runtime.env
ExecStart=/opt/efm-fir/current/backend/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
Restart=on-failure
RestartSec=5
TimeoutStopSec=30
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
ProtectHome=true
ProtectSystem=strict
ProtectKernelTunables=true
ProtectControlGroups=true

[Install]
WantedBy=multi-user.target
```

One worker is intentional because Metabase already consumes substantial memory. `127.0.0.1` prevents direct access from user networks. There is no `--reload`.

If the database service is installed under a versioned unit or a remote DB is later selected, review the `After=` dependency rather than guessing.

## 14.3 Validate and start

Before enabling, inspect the file:

```bash
sudo systemd-analyze verify /etc/systemd/system/efm-fir-api.service
```

If validation succeeds:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now efm-fir-api
sudo systemctl status efm-fir-api --no-pager
```

This affects only the new `efm-fir-api` service. It must not mention or modify Metabase.

## 14.4 Verify API listener and health

```bash
sudo ss -ltnp '( sport = :8000 )'
curl --fail --silent --show-error http://127.0.0.1:8000/api/health
curl --fail --silent --show-error http://127.0.0.1:8000/api/health/db
```

Expected:
- listener is `127.0.0.1:8000`, not `0.0.0.0:8000`;
- liveness returns `{"status":"ok"}`;
- database readiness returns `{"status":"ok","database":"connected"}`.

If the API is not healthy, do not proceed to user access.

## 14.5 Service operations

```bash
sudo systemctl status efm-fir-api --no-pager
sudo journalctl -u efm-fir-api -n 100 --no-pager
sudo journalctl -u efm-fir-api -f
```

Controlled restart:

```bash
sudo systemctl restart efm-fir-api
```

Stop:

```bash
sudo systemctl stop efm-fir-api
```

Start:

```bash
sudo systemctl start efm-fir-api
```

Do not restart Metabase. Review logs for sensitive values before sharing them.

---

# 15. Configure frontend hosting and reverse proxy

## 15.1 Confirm Caddy and port state

```bash
command -v caddy || true
systemctl status caddy --no-pager
sudo ss -ltnp
sudo ss -ltnp '( sport = :8080 )'
```

If Caddy is installed or running, stop and obtain its configuration owner approval. If port 8080 is occupied, do not kill the process or choose another port without approval.

## 15.2 Install Caddy

The existing repository deployment guide recommends Caddy. It is a suitable single service for static file serving and reverse proxying. It is not confirmed as installed on this VM.

Install only from the bank's approved Ubuntu repository or a signed offline package bundle, after verifying package provenance and dependencies. Do not add an external Caddy repository or download packages directly to the restricted server without approval.

After installation, inspect service status and default configuration before making changes. Do not overwrite a pre-existing Caddyfile.

## 15.3 UAT Caddy configuration

Only after approval to use TCP 8080 and confirmation it is free, configure `/etc/caddy/Caddyfile` for this dedicated service.

```caddyfile
http://10.57.10.18:8080 {
    encode zstd gzip

    handle /api /api/* {
        reverse_proxy 127.0.0.1:8000
    }

    handle {
        root * /opt/efm-fir/current/frontend/dist
        try_files {path} /index.html
        file_server
    }
}
```

This configuration:
- listens on the explicit UAT IP and port 8080;
- forwards API calls to loopback FastAPI;
- serves static files from the Vite build;
- returns `index.html` for React client-side routes.

It does not configure port 443. Do not add a catch-all site, automatic HTTPS site, or unrelated proxy configuration.

## 15.4 Validate before reload

```bash
sudo caddy validate --config /etc/caddy/Caddyfile
```

If validation succeeds, ask the Caddy/service owner to confirm the exact reload impact. Then:

```bash
sudo systemctl reload caddy
sudo systemctl status caddy --no-pager
```

If Caddy cannot reload or reports a listener conflict, do not stop other web services. Restore only the previous Caddy configuration from the approved backup and escalate.

## 15.5 Same-origin API and CORS

The browser opens `http://10.57.10.18:8080` and calls `/api/...` on the same origin. Caddy forwards those requests internally. This avoids needing a separate browser API hostname and minimizes CORS complexity.

Set `CORS_ORIGINS=http://10.57.10.18:8080` for this approved HTTP UAT origin. Restart only `efm-fir-api` after changing the runtime environment file.

For production, use the exact HTTPS origin. Do not use `*` as a production CORS origin.

## 15.6 Future HTTPS

For production or any live/confidential data, use HTTPS with a bank-issued certificate. Obtain:
- approved DNS name and DNS record;
- bank PKI certificate and private key;
- certificate SAN matching the hostname;
- trusted issuing CA on client workstations;
- network approval for the HTTPS listener.

Do not use the existing Metabase port 443 or modify its TLS configuration. The production transition must use a separately approved listener/host or a formally designed shared web-tier change. This manual does not authorize sharing or taking over port 443.

---

# 16. Configure network access

## 16.1 Required UAT access

The network team should allow inbound TCP 8080 to `10.57.10.18` only from the approved UAT VLAN/subnet. The exact source subnet must be supplied by the network team; do not invent it.

No inbound user-network access is required for ports:
- 8000 (FastAPI);
- 5432 (PostgreSQL);
- 5173 (Vite development server).

Keep SSH under existing administration controls. Do not modify routes or firewall settings as part of this manual.

## 16.2 Verify local listener

```bash
sudo ss -ltnp
```

Expected:
- Caddy listening on the approved interface and port 8080;
- FastAPI on `127.0.0.1:8000`;
- PostgreSQL on loopback only;
- existing Metabase listeners unchanged.

## 16.3 Verify from an authorized workstation

From an approved workstation on the UAT VLAN:

```bash
curl -I http://10.57.10.18:8080
```

Expected HTTP success response, typically `200 OK`. Then open the URL in an approved browser.

If it fails, check the Caddy service, listener, network approval and client VLAN. Do not open additional ports as a troubleshooting shortcut.

---

# 17. Application testing

## 17.1 Testing boundary

Use synthetic records only. Do not run `pytest` or any automated test suite against the UAT application database. The repository warns that the test harness can drop and rebuild the test database schema. A separate disposable test database is required for automated tests.

UAT business testing should be performed through the browser using named test accounts and an approved role matrix.

## 17.2 Technical smoke tests

| Test | Procedure | Expected result |
|---|---|---|
| Frontend | Browse `http://10.57.10.18:8080` | Login screen loads |
| Static asset | Browser developer tools, Network tab | JS/CSS assets load without 404 |
| API liveness | `curl http://127.0.0.1:8000/api/health` on server | `{"status":"ok"}` |
| DB readiness | `curl http://127.0.0.1:8000/api/health/db` | Connected response |
| Port isolation | `ss -ltnp` | API only on loopback |
| Metabase | `systemctl status metabase.service` | Still active |
| Frontend route | Refresh a nested UI route | Caddy returns SPA entry file |
| Logs | `journalctl -u efm-fir-api` | No startup tracebacks/secrets |

## 17.3 Business UAT scenarios

Use synthetic names, identifiers, accounts, phone numbers and transactions that cannot be mistaken for real customers.

| Area | Test | Expected result |
|---|---|---|
| Login | Valid named test account | User authenticates |
| Invalid login | Wrong password | Generic authentication failure |
| Logout | Use logout action | Token revoked; subsequent protected request rejected |
| Role access | Sign in as each approved role | Only permitted actions available |
| Direct API authorization | Attempt prohibited action through API test client | Backend denies access; UI hiding alone is not accepted |
| Incident creation | Create synthetic incident | Record saved with generated reference |
| Incident search | Search by approved synthetic reference | Correct record returned |
| Incident detail | Open incident | Expected fields and history shown |
| Associations | Associate synthetic entity/victim/indicator | Correct link and history displayed |
| Dashboard | Review totals and filters | Totals reconcile to synthetic test records |
| Financial amounts | Include ETB, USD and EUR examples | Currency groups remain separate |
| Exports | Export permitted report | Correct columns and access restrictions |
| Audit | Perform create/update/review actions | Corresponding audit events appear |
| Reference data | Inspect approved fraud types/statuses | Values match signed business list |
| Encryption | Create synthetic protected profile data | Values are masked in unauthorized views |
| HMAC lookup | Search same synthetic identifier | Exact-match lookup works |
| Browser refresh | Refresh authenticated route | App route loads; session behavior matches policy |
| Session expiry | Wait for configured expiry | Expired token is rejected |
| Error handling | Submit invalid data | Validation response, not unhandled 500 |
| Permissions | Attempt restricted data reveal | Backend denies/omits protected values |

## 17.4 Evidence

Record:
- tester name and role;
- test ID;
- date/time;
- synthetic record reference;
- expected result;
- actual result;
- pass/fail;
- defect/ticket reference;
- retest result.

Do not capture real personal data, secrets, bearer tokens or database URLs in screenshots.

## 17.5 Important current acceptance gaps

The repository's UAT plan records several tests as not run or pending approval, including full role/access tests, maker-checker/self-review boundaries, scope enforcement, business reconciliation and browser walkthrough. The UAT owner must resolve these before declaring acceptance.

---

# 18. Backup and recovery

## 18.1 Backup objectives

The DBA and application owner must define:
- Recovery Point Objective (RPO): maximum acceptable data loss measured in time.
- Recovery Time Objective (RTO): maximum acceptable service restoration time.
- retention period;
- encryption and key custody;
- backup location and off-host protection;
- restore test schedule;
- responsible operator and approver.

A backup is not proven until it has been restored and checked.

## 18.2 Logical backup

For a new UAT database, a DBA can run:

```bash
sudo -u postgres pg_dump -Fc -d efm_fir_uat -f /approved/backup/location/efm_fir_uat_$(date +%Y%m%d_%H%M%S).dump
```

The output is a PostgreSQL custom-format dump. The destination must be an approved protected filesystem with adequate space. Encrypt and transfer/store according to bank policy.

Check archive readability:

```bash
pg_restore --list /approved/backup/location/<BACKUP_FILE>.dump
```

Do not print or share sensitive backup contents.

## 18.3 Restore to a separate recovery database

Never restore over the live database as an experiment. The DBA should create a separately approved empty recovery database and restore into it.

Example pattern, only after DBA approval:

```bash
sudo -u postgres createdb efm_fir_uat_restore_check
sudo -u postgres pg_restore \
  --dbname=efm_fir_uat_restore_check \
  --no-owner \
  /approved/backup/location/<BACKUP_FILE>.dump
```

Verify schema, record counts, audit history, financial values and protected-field decryption using the matching encryption/HMAC keys. Do not use `--clean` or restore into an existing database unless a separately approved recovery plan explicitly requires it.

## 18.4 Physical backup and PITR

Physical base backups and Point-in-Time Recovery (PITR) require WAL archiving, storage, monitoring, retention and tested restore procedures. These are DBA-designed controls, not enabled by the commands in this guide. Use the bank's approved PostgreSQL backup platform.

## 18.5 Key backup

Database backups alone are insufficient. Protect and recover:
- `FIELD_ENCRYPTION_KEY`;
- `HMAC_LOOKUP_KEY`;
- JWT secret according to the token/session recovery policy;
- database credentials.

Field encryption and HMAC keys require strict access control and secure recovery. Losing encryption key material can make protected values unreadable; losing HMAC key material can break exact lookup continuity.

## 18.6 Application release rollback

Application rollback means switching the `current` symlink to a previously approved release and restarting only EFM-FIR. This is safe only if the old application code is compatible with the already-migrated schema.

Database rollback is different. Revision 0001 is forward-only, as are migrations 0005, 0006 and 0007. Do not run downgrade. Recovery may require restoring the pre-change backup into a controlled database or applying a reviewed corrective forward migration. A restore may lose writes after the backup point and requires an explicit decision.

---

# 19. Maintenance and operations

## 19.1 Routine service commands

```bash
sudo systemctl status efm-fir-api --no-pager
sudo systemctl start efm-fir-api
sudo systemctl stop efm-fir-api
sudo systemctl restart efm-fir-api
sudo journalctl -u efm-fir-api -n 100 --no-pager
```

Only operate on `efm-fir-api`. Do not use broad commands that restart all services.

## 19.2 Memory and CPU

```bash
free -h
ps -o pid,ppid,%cpu,%mem,rss,cmd -C uvicorn
systemctl status metabase.service --no-pager
```

Monitor Metabase and EFM-FIR together. If memory pressure occurs, investigate EFM-FIR workload and PostgreSQL first. Do not change Metabase JVM configuration without its owner.

## 19.3 Disk

```bash
df -hT
du -sh /opt/efm-fir/releases/*
du -sh /var/lib/postgresql
```

Do not delete old releases or database files without the retention owner. Never manually remove files from PostgreSQL's data directory.

## 19.4 PostgreSQL health

```bash
sudo -u postgres pg_isready
sudo -u postgres psql -d efm_fir_uat -c "SELECT current_database(), now();"
```

Use DBA-approved monitoring for connection counts, locks, disk growth and backup completion.

## 19.5 Release update process

1. Obtain approved source commit and change ticket.
2. Build frontend and Python wheelhouse on approved builder.
3. Run code/dependency scans and tests on separate disposable test infrastructure.
4. Review migration graph and migration SQL.
5. Package release and generate SHA256SUMS.
6. Transfer through approved channel and verify checksums.
7. Create a new release directory; never overwrite current release.
8. Create a release-specific virtual environment and install wheels offline.
9. Review and apply migrations under DBA approval.
10. Update `/opt/efm-fir/current` during the approved change.
11. Restart only `efm-fir-api`; reload Caddy only if its configuration changed.
12. Run smoke tests and business checks.
13. Retain previous release and backup according to retention rules.

Atomic symlink switch pattern, only after the new release has been fully prepared:

```bash
sudo ln -sfn /opt/efm-fir/releases/<NEW_RELEASE_ID> /opt/efm-fir/current.next
sudo mv -Tf /opt/efm-fir/current.next /opt/efm-fir/current
sudo systemctl restart efm-fir-api
```

Confirm the exact symlink behavior and target before running. If `current` is not a symlink or the path differs, stop.

## 19.6 Access reviews

Review named user accounts, active status, roles, privileged access and audit events periodically. Remove access only through approved identity and business processes. Do not share administrator accounts.

## 19.7 TLS renewal

Production TLS renewal must be coordinated with bank PKI, DNS and network teams. Verify certificate chain, hostname/SAN and expiry. Never replace the Metabase certificate or its port 443 configuration as part of EFM-FIR maintenance.

---

# 20. Troubleshooting

| Symptom | Meaning / diagnosis | Safe action | Do not do |
|---|---|---|---|
| GitHub timeout | Server egress blocked or unavailable | Build elsewhere; approved transfer | Change proxy/firewall to bypass policy |
| DNS failure | Resolver cannot resolve host | Ask network team; inspect `getent hosts` | Hard-code public DNS or alter routes |
| pip package missing | Wheelhouse incomplete or incompatible | Rebuild wheelhouse on compatible Linux/Python | Remove `--no-index` on server |
| Python import error | Dependency missing or wrong environment | Check venv, pip check, manifest | Install globally with sudo pip |
| npm build failure | TypeScript/dependency/build issue | Inspect error, lockfile, approved Node version | Copy partial `dist` |
| PostgreSQL connection refused | Service stopped, wrong socket/port or bind | `systemctl status postgresql`, `pg_isready`, DBA review | Expose 5432 to network |
| DB authentication failed | Wrong role/password/auth method | Verify secret provisioning and SCRAM configuration | Put password in command history |
| Alembic error | Wrong URL, revision conflict, schema issue | Stop; verify DB identity, `current`, `heads`; DBA review | Downgrade or edit `alembic_version` manually |
| Missing env variable | Runtime file incomplete or unreadable | Check file metadata and variable names without printing secrets | `cat runtime.env` into ticket/chat |
| FastAPI fails | Startup/config/import/DB issue | `journalctl -u efm-fir-api`; inspect generic error | Enable reload or expose port 8000 |
| Port 8000 occupied | Another listener owns it | Identify process; stop and escalate | Kill process blindly |
| Port 8080 occupied | Existing service/listener | Identify owner and request approved port decision | Stop service or pick arbitrary port |
| Caddy validation fails | Syntax/path/certificate issue | `caddy validate`; restore previous Caddy config | Edit port 443 or overwrite unknown config |
| CORS error | Browser origin not in `CORS_ORIGINS` | Set exact approved origin, restart EFM-FIR API | Use wildcard origins |
| Blank frontend | Missing assets, wrong root, JS error | Browser console/network; verify `dist/index.html` | Run Vite dev server on bank network |
| API 404 | Wrong proxy path or API prefix | Check Caddy `/api` handler and route | Remove `/api` prefix without source review |
| Permission denied | File ownership/mode/service sandbox | Inspect `namei -l`, `stat`, service user access | `chmod -R 777` |
| Encryption failure | Wrong/missing field key or corrupted ciphertext | Restore correct key from secure backup; investigate | Generate a new key and overwrite old |
| HMAC lookup mismatch | HMAC key changed or identifier normalization mismatch | Verify correct key and test synthetic value | Rotate HMAC key casually |
| Out of memory | VM memory pressure | Review RSS, worker count, DB workload, swap | Change Metabase heap or add workers blindly |
| Health API returns 503 DB | API up, DB unavailable | DBA checks service, connection, role and database | Restart Metabase |
| Admin bootstrap refuses | Existing active administrator or username collision | Inspect through approved process | Add `--allow-additional` without approval |
| UAT seed refuses at 0005 | Seed script revision guard is stale | Do not bypass; fix script in source or create records manually | Change Alembic version table |

Useful diagnostics:

```bash
sudo systemctl status efm-fir-api --no-pager
sudo journalctl -u efm-fir-api -n 150 --no-pager
sudo ss -ltnp
sudo -u postgres pg_isready
df -h
free -h
```

Before sending logs to a vendor or ticket, review and redact tokens, passwords, database URLs, personal data, account numbers and encryption material.

---

# 21. Production readiness assessment

## 21.1 Current repository limitations

The repository's `DEPLOYMENT_READINESS.md`, `README.md` and `UAT_TEST_PLAN.md` explicitly state that production is not approved. The following concerns must be assessed and remediated or formally accepted by the authorized risk owners.

| Area | Current source-based observation | Production requirement |
|---|---|---|
| MFA / SSO | No built-in MFA/SSO identified in inspected auth implementation | Integrate approved enterprise identity provider and MFA |
| Login throttling | No login throttling evident in inspected login route | Rate limiting, lockout/risk controls and monitoring |
| Browser token storage | Bearer token in `sessionStorage` | Security review of XSS/token exposure and preferred session architecture |
| Audit integrity | Application audit events exist; database-enforced append-only protection not established | Tamper-resistant audit storage, privileged separation and monitoring |
| Encryption key versioning | Current field encryption derives from one configured key | Versioned key lifecycle, rotation and recovery design |
| HMAC rotation | One lookup key supports exact-match lookup | Re-index/rotation strategy preserving lookup continuity |
| Legacy plaintext data | Readiness assessment flags legacy plaintext concerns | Inventory, migration, verification and retention decision |
| Reference data | Bank-specific branches/reporting values require owner input | Controlled approval, correction, deactivation and history |
| Assignment boundaries | Current scope and assignment model require business decisions | Explicit ownership, branch/division scope and API enforcement |
| Maker-checker | UAT plan identifies possible self-review/multi-role issue | Enforce separation of duties in backend and test it |
| Security headers | Must be configured and tested at web tier | CSP, HSTS for HTTPS, frame, content-type and referrer policy |
| Session management | JWT expiry default 30 minutes; revocation route exists | Approved idle/absolute timeout, revocation, browser policy |
| Backup recovery | Requires bank-designed backup and tested restore | Demonstrated RPO/RTO, key recovery and restore evidence |
| Privacy / retention | Requires bank policy and records-owner decisions | Data classification, purpose, retention, disposal, access logging |
| TLS | HTTP proposed only for tightly restricted synthetic UAT if approved | Bank-issued TLS for production |
| Business acceptance | Multiple UAT scenarios remain pending/not run | Signed role-based end-to-end UAT |
| Capacity | Metabase uses significant RAM on same VM | Load test, resource limits and preferably dedicated production host |

## 21.2 Authentication facts

The inspected source uses Argon2id password hashing and JWT bearer tokens. Logout revokes a token. The token is stored in browser `sessionStorage`. The login route writes an audit/last-login commit, but no MFA or rate-limiting control is evident in the inspected route.

These are source observations, not a full security audit.

## 21.3 Application scope facts

The README says EFM-FIR is a manually reported incident registry and complements Clari5. It does not integrate directly with Clari5 or perform transaction monitoring/blocking. Do not describe it as a real-time fraud detection engine.

## 21.4 Production transition gates

Production requires all of the following:
1. Dedicated production VM or approved production architecture.
2. Security architecture and application penetration test.
3. MFA/SSO and login abuse controls.
4. Approved role matrix and separation-of-duties enforcement.
5. Audit integrity and monitoring.
6. Key versioning, rotation and recovery design.
7. TLS, DNS and network approvals.
8. Database HA/backup/PITR and restore rehearsal.
9. Privacy, retention and data classification approval.
10. Business acceptance and operational support handover.
11. Capacity and performance testing.
12. Formal production change and go-live approval.

Deployment alone does not make EFM-FIR production-ready.

---

# 22. Final deployment checklist

## 22.1 Source and release

- [ ] Repository and branch confirmed.
- [ ] Full source commit recorded.
- [ ] Source tree reviewed.
- [ ] Backend requirements reviewed.
- [ ] Frontend lockfile present and used with `npm ci`.
- [ ] Frontend production build successful.
- [ ] Python wheelhouse matches Ubuntu/Python/architecture.
- [ ] Dependency versions recorded and scanned.
- [ ] Migration heads recorded from exact release.
- [ ] `seed_uat_data.py` revision mismatch resolved or script not used.
- [ ] No `.env`, secrets, keys, local DB, real banking records, `.git`, `node_modules` or unreviewed files packaged.
- [ ] Manifest and SHA256SUMS created.
- [ ] Checksums verified after transfer.
- [ ] Artifact transfer approved.

## 22.2 Existing server protection

- [ ] Hostname/IP verified.
- [ ] Metabase service baseline recorded.
- [ ] Metabase remains active.
- [ ] Metabase systemd unit unchanged.
- [ ] Metabase Oracle connection untouched.
- [ ] Ports 3000 and 443 untouched.
- [ ] Port 8080 checked and approved.
- [ ] Caddy ownership/state checked.
- [ ] No unapproved firewall or route changes.

## 22.3 Linux and application

- [ ] `efmfir` service account created and non-login.
- [ ] `/opt/efm-fir` directories created with least privilege.
- [ ] Release files root-owned/read-only.
- [ ] Per-release virtual environment installed offline.
- [ ] `pip check` successful.
- [ ] Python compile check successful.
- [ ] Runtime environment file root-owned, mode 0640.
- [ ] API bound only to `127.0.0.1:8000`.
- [ ] One Uvicorn worker used initially.
- [ ] systemd service validated and running.
- [ ] No `--reload`.

## 22.4 Database and migrations

- [ ] PostgreSQL package source approved.
- [ ] PostgreSQL service/cluster verified.
- [ ] Local-only listener confirmed.
- [ ] `efm_fir_uat` confirmed new and empty before creation.
- [ ] Separate `efmfir_migrator` and `efmfir_app` roles created.
- [ ] SCRAM authentication confirmed.
- [ ] Runtime role does not own schema or have DDL privileges.
- [ ] Database backup created and readable.
- [ ] Target DB identity/current revision recorded.
- [ ] Alembic heads and migration SQL reviewed.
- [ ] Migrations applied explicitly by migration role.
- [ ] Current revision verified at release head.
- [ ] Automated tests not run against UAT/production.

## 22.5 Secrets

- [ ] JWT secret generated uniquely.
- [ ] Field encryption key generated uniquely.
- [ ] HMAC lookup key generated separately.
- [ ] Keys stored in approved secret store.
- [ ] Recovery ownership and backup confirmed.
- [ ] Database URL safely encoded and not logged.
- [ ] UAT secrets not reused in production.
- [ ] Administrator password entered interactively.

## 22.6 Frontend, network and UAT

- [ ] Caddy package provenance approved.
- [ ] Caddy configuration validated.
- [ ] Frontend served from `dist`.
- [ ] `/api` reverse proxy works.
- [ ] SPA refresh works.
- [ ] Exact CORS origin configured.
- [ ] TCP 8080 approved from UAT VLAN only.
- [ ] API 8000 and PostgreSQL 5432 not exposed.
- [ ] UAT users can access the application.
- [ ] Synthetic-only test data used.
- [ ] Role, permission, incident, dashboard, report and audit tests completed.
- [ ] Evidence and defects recorded.
- [ ] Business UAT sign-off received.

## 22.7 Operations and recovery

- [ ] Monitoring and alert ownership defined.
- [ ] Log review and redaction process defined.
- [ ] Disk and memory monitoring active.
- [ ] Database backup schedule approved.
- [ ] Restore test completed.
- [ ] Encryption/HMAC key recovery tested.
- [ ] Previous application release retained.
- [ ] Rollback decision and procedure documented.
- [ ] Support contacts and escalation path documented.

## 22.8 Production approval

- [ ] MFA/SSO decision and implementation approved.
- [ ] Login throttling approved and implemented.
- [ ] Browser token/session model reviewed.
- [ ] Audit tamper-resistance reviewed.
- [ ] Encryption/HMAC key rotation designed.
- [ ] Data retention/privacy approved.
- [ ] Assignment/maker-checker boundaries approved.
- [ ] TLS/DNS/network architecture approved.
- [ ] Penetration test and remediation complete.
- [ ] Production backup/DR and capacity tests complete.
- [ ] Formal production go-live approval obtained.

---

# 23. References and source-verification record

## 23.1 Application source references

All application-specific facts in this manual were checked against the repository at source revision:

`1fcb58d740f5f4fc228e300d4c7da01f1d208247`

Key files:
- Repository: https://github.com/Gashaw512/EFM-FIR
- Existing Linux deployment guide: https://github.com/Gashaw512/EFM-FIR/blob/master/LINUX_DEPLOYMENT_GUIDE.md
- Backend requirements: https://github.com/Gashaw512/EFM-FIR/blob/master/backend/requirements.txt
- Backend configuration: https://github.com/Gashaw512/EFM-FIR/blob/master/backend/app/core/config.py
- FastAPI entry point: https://github.com/Gashaw512/EFM-FIR/blob/master/backend/app/main.py
- Authentication: https://github.com/Gashaw512/EFM-FIR/blob/master/backend/app/api/auth.py
- Security: https://github.com/Gashaw512/EFM-FIR/blob/master/backend/app/core/security.py
- Field cryptography: https://github.com/Gashaw512/EFM-FIR/blob/master/backend/app/services/field_crypto.py
- Alembic environment: https://github.com/Gashaw512/EFM-FIR/blob/master/backend/migrations/env.py
- Admin bootstrap: https://github.com/Gashaw512/EFM-FIR/blob/master/backend/scripts/create_admin.py
- UAT seed: https://github.com/Gashaw512/EFM-FIR/blob/master/backend/scripts/seed_uat_data.py
- Deployment readiness: https://github.com/Gashaw512/EFM-FIR/blob/master/DEPLOYMENT_READINESS.md
- UAT test plan: https://github.com/Gashaw512/EFM-FIR/blob/master/UAT_TEST_PLAN.md

## 23.2 Official technical documentation

- Ubuntu Server: https://ubuntu.com/server/docs/
- Ubuntu PostgreSQL: https://ubuntu.com/server/docs/install-and-configure-postgresql/
- PostgreSQL documentation: https://www.postgresql.org/docs/
- Python documentation: https://docs.python.org/3/
- Node.js documentation and release schedule: https://nodejs.org/en/docs/ and https://nodejs.org/en/about/previous-releases
- npm documentation: https://docs.npmjs.com/
- Caddy documentation: https://caddyserver.com/docs/
- systemd manual pages: https://www.freedesktop.org/software/systemd/man/
- FastAPI deployment concepts: https://fastapi.tiangolo.com/deployment/
- Alembic documentation: https://alembic.sqlalchemy.org/
- SQLAlchemy documentation: https://docs.sqlalchemy.org/

## 23.3 Confirmed facts versus items requiring confirmation

**Confirmed from repository source**
- FastAPI application entry point is `app.main:app`.
- API routes are included under `/api`.
- Health routes are `/api/health` and `/api/health/db`.
- Frontend defaults to `/api`.
- Frontend build script is `tsc -b && vite build`.
- `requirements.txt` contains the dependencies listed in Chapter 4.
- The current checked source tree contains migrations 0001–0007.
- Admin bootstrap prompts securely for a password if the environment variable is absent.
- Field encryption and HMAC lookup require stable separate keys.
- UAT seed script has a hard-coded revision check for `0005`.
- Production is not approved in repository documentation.

**Must be re-confirmed on the actual target**
- Current Metabase health and resource use.
- Port 8080 availability and approval.
- Whether Caddy is installed or managed by another team.
- PostgreSQL package candidate and approved version.
- PostgreSQL cluster status after installation.
- Database and role nonexistence before creation.
- Target Alembic revision.
- Actual UAT VLAN source ranges.
- Firewall/network rules.
- Secret manager integration and TLS certificate plan.
- Final business reference values and role matrix.

**End of manual**
