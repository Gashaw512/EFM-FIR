
#!/usr/bin/env bash
set -Eeuo pipefail

# ==========================================
# EFM-FIR UAT Deployment Script
# ==========================================

APP_DIR="/home/fraud/EFM-FIR"
RELEASES_DIR="/opt/efm-fir/releases"
CURRENT="/opt/efm-fir/current"
FRONTEND="/var/www/efm-fir"
MIGRATION_ENV="/etc/efm-fir/migration.env"

# Set RUN_MIGRATIONS=YES only when an approved
# database migration is required.
RUN_MIGRATIONS="${RUN_MIGRATIONS:-NO}"
DB_BACKUP_FILE="${DB_BACKUP_FILE:-}"

# ==========================================
# INITIAL VALIDATION
# ==========================================

if [[ "$EUID" -eq 0 ]]; then
    echo "ERROR: Run this script as the fraud user, not root."
    exit 1
fi

cd "$APP_DIR"

echo "=== VERIFY DEPLOYMENT BRANCH ==="
BRANCH=$(git branch --show-current)

if [[ "$BRANCH" != "master" ]]; then
    echo "ERROR: Expected master branch. Found: $BRANCH"
    exit 1
fi

echo "=== DISCARD GENERATED BUILD METADATA ONLY ==="
if git ls-files --error-unmatch frontend/tsconfig.tsbuildinfo >/dev/null 2>&1; then
    git restore -- frontend/tsconfig.tsbuildinfo
fi

echo "=== VERIFY CLEAN WORKING TREE ==="
git status --short

if [[ -n "$(git status --porcelain)" ]]; then
    echo "ERROR: Unexpected local changes. Deployment stopped."
    exit 1
fi

# ==========================================
# RETRIEVE APPROVED SOURCE
# ==========================================

echo "=== FETCH AND UPDATE MASTER ==="
git fetch origin
git pull --ff-only origin master

COMMIT=$(git rev-parse HEAD)
RELEASE_ID=$(date -u +%Y%m%d-%H%M%S)
RELEASE="$RELEASES_DIR/$RELEASE_ID"

echo "=== DEPLOYMENT SOURCE ==="
git log -1 --oneline
echo "Commit: $COMMIT"
echo "Release: $RELEASE"

# ==========================================
# CREATE RELEASE
# ==========================================

echo "=== CREATE RELEASE DIRECTORY ==="
sudo install -d -o fraud -g fraud -m 0750 "$RELEASE"

echo "=== EXTRACT APPROVED SOURCE ==="
git archive "$COMMIT" | sudo tar -xf - -C "$RELEASE"

echo "$COMMIT" | sudo tee "$RELEASE/DEPLOYED_COMMIT" >/dev/null
sudo chown -R fraud:fraud "$RELEASE"

test -f "$RELEASE/backend/app/main.py"
test -f "$RELEASE/backend/requirements.txt"
test -f "$RELEASE/frontend/package.json"
test -f "$RELEASE/frontend/package-lock.json"

# ==========================================
# BACKEND ENVIRONMENT
# ==========================================

echo "=== IDENTIFY PREVIOUS RELEASE ==="
OLD=$(sudo readlink -f "$CURRENT")

if [[ ! -f "$OLD/backend/app/main.py" ]]; then
    echo "ERROR: Previous release cannot be verified."
    exit 1
fi

echo "Previous release: $OLD"

echo "=== CHECK PYTHON DEPENDENCIES ==="
if ! diff -u "$OLD/backend/requirements.txt" \
    "$RELEASE/backend/requirements.txt"; then
    echo "ERROR: Python requirements changed."
    echo "Prepare and test a separate virtual environment first."
    exit 1
fi

echo "=== VERIFY EXISTING VIRTUAL ENVIRONMENT ==="
VENV=$(sudo readlink -f "$OLD/backend/.venv")

sudo test -x "$VENV/bin/uvicorn"
sudo test -x "$VENV/bin/alembic"

echo "=== ATTACH EXISTING VIRTUAL ENVIRONMENT ==="
sudo ln -s "$VENV" "$RELEASE/backend/.venv"

# ==========================================
# DATABASE MIGRATION CHECK
# ==========================================

echo "=== CHECK ALEMBIC MIGRATION HEADS ==="

sudo bash <<ROOT
set -e
cd "$RELEASE/backend"
.venv/bin/alembic heads
ROOT

echo "=== CHECK CURRENT DATABASE REVISION ==="

sudo bash <<ROOT
set -e
cd "$RELEASE/backend"
set -a
source "$MIGRATION_ENV"
set +a
.venv/bin/alembic current
ROOT

if [[ "$RUN_MIGRATIONS" == "YES" ]]; then

    echo "=== VALIDATE DATABASE BACKUP ==="

    if [[ -z "$DB_BACKUP_FILE" || ! -s "$DB_BACKUP_FILE" ]]; then
        echo "ERROR: A valid database backup file is required."
        exit 1
    fi

    sudo pg_restore --list "$DB_BACKUP_FILE" >/dev/null

    echo "=== APPLY APPROVED MIGRATIONS ==="

    sudo bash <<ROOT
set -e
cd "$RELEASE/backend"
set -a
source "$MIGRATION_ENV"
set +a
.venv/bin/alembic upgrade head
.venv/bin/alembic current
ROOT

else
    echo "=== MIGRATIONS NOT REQUESTED ==="
    echo "Database schema will not be modified."
fi

# ==========================================
# FRONTEND BUILD
# ==========================================

echo "=== BUILD FRONTEND ==="

cd "$RELEASE/frontend"

npm ci
npm run build

test -s dist/index.html

echo "=== VERIFY FRONTEND BUILD ==="
ls -lah dist/

# ==========================================
# FRONTEND BACKUP AND ACTIVATION
# ==========================================

FRONTEND_BACKUP="/var/backups/efm-fir/frontend_before_${RELEASE_ID}"

echo "=== ACTIVATE DEPLOYMENT ==="

sudo bash <<ROOT
set -Eeuo pipefail

RELEASE="$RELEASE"
OLD="$OLD"
FRONTEND="$FRONTEND"
BACKUP="$FRONTEND_BACKUP"
ACTIVATED=0

rollback() {
    STATUS=\$?
    trap - ERR
    set +e

    echo "=== DEPLOYMENT ERROR: ATTEMPTING ROLLBACK ==="

    if [[ -d "\$BACKUP" ]]; then
        rsync -a --delete "\$BACKUP/" "\$FRONTEND/"
        echo "Previous frontend restored."
    fi

    if [[ -f "\$OLD/backend/app/main.py" ]]; then
        ln -sfn "\$OLD" /opt/efm-fir/current.rollback
        mv -Tf /opt/efm-fir/current.rollback /opt/efm-fir/current
        systemctl restart efm-fir
        echo "Previous backend release restored."
    fi

    echo "Rollback attempt finished. Check service logs."
    exit "\$STATUS"
}

trap rollback ERR

echo "=== BACK UP CURRENT FRONTEND ==="
install -d -m 0750 /var/backups/efm-fir
cp -a "\$FRONTEND" "\$BACKUP"

echo "Frontend backup: \$BACKUP"

echo "=== PUBLISH NEW FRONTEND ==="
rsync -a --delete "\$RELEASE/frontend/dist/" "\$FRONTEND/"

test -s "\$FRONTEND/index.html"

echo "=== SWITCH BACKEND RELEASE ==="
ln -sfn "\$RELEASE" /opt/efm-fir/current.next
mv -Tf /opt/efm-fir/current.next /opt/efm-fir/current

ACTIVATED=1

echo "=== RESTART BACKEND ==="
systemctl restart efm-fir

echo "=== VERIFY BACKEND SERVICE ==="
systemctl is-active efm-fir

echo "=== VERIFY BACKEND HEALTH ==="
HEALTH_OK=0

for attempt in {1..10}; do
    if curl --fail --silent --show-error \
        http://127.0.0.1:8000/api/health; then
        HEALTH_OK=1
        break
    fi
    sleep 3
done

test "\$HEALTH_OK" -eq 1

echo
echo "=== VERIFY DATABASE HEALTH ==="
curl --fail --silent --show-error \
    http://127.0.0.1:8000/api/health/db

echo
echo "=== VERIFY FRONTEND ==="
curl --fail --silent --show-error -I \
    http://172.16.23.22:8081

echo "=== VERIFY NGINX ==="
nginx -t

echo "=== VERIFY ACTIVE RELEASE ==="
readlink -f /opt/efm-fir/current
cat /opt/efm-fir/current/DEPLOYED_COMMIT

echo "=== DEPLOYMENT SUCCESSFUL ==="

trap - ERR
ROOT

echo "=== DEPLOYMENT FINISHED ==="
echo "Release: $RELEASE"
echo "Previous release: $OLD"
echo "Frontend backup: $FRONTEND_BACKUP"
