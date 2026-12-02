
#!/usr/bin/env bash
set -Eeuo pipefail
umask 027

# ============================================================
# EFM-FIR UAT DEPLOYMENT
#
# Architecture:
#   FastAPI + systemd
#   React/Vite static frontend + Nginx
#   Host PostgreSQL
#   No Docker
#
# Run:
#   bash scripts/deploy-uat.sh
#
# Database migrations are disabled by default.
# To explicitly request approved migrations:
#   RUN_MIGRATIONS=YES DB_BACKUP_FILE=/path/to/backup.dump \
#       bash scripts/deploy-uat.sh
# ============================================================

APP_DIR="/home/fraud/EFM-FIR"
RELEASES_DIR="/opt/efm-fir/releases"
CURRENT="/opt/efm-fir/current"
FRONTEND="/var/www/efm-fir"
BACKUP_DIR="/var/backups/efm-fir"
MIGRATION_ENV="/etc/efm-fir/migration.env"
SERVICE="efm-fir"
HEALTH_URL="http://127.0.0.1:8000/api/health"
DB_HEALTH_URL="http://127.0.0.1:8000/api/health/db"
FRONTEND_URL="http://172.16.23.22:8081"

RUN_MIGRATIONS="${RUN_MIGRATIONS:-NO}"
DB_BACKUP_FILE="${DB_BACKUP_FILE:-}"

RELEASE=""
RELEASE_ID=""
OLD=""
OLD_VENV=""
BUILD_ROOT=""
BUILD_DIST=""
FRONTEND_BACKUP=""
STAGE="INITIAL VALIDATION"

ACTIVATION_STARTED=0
FRONTEND_BACKUP_CREATED=0
FRONTEND_PUBLISHED=0
BACKEND_SWITCHED=0
MIGRATIONS_APPLIED=0

# ------------------------------------------------------------
# LOGGING AND ERROR HANDLING
# ------------------------------------------------------------

log() {
    printf '\n=== %s ===\n' "$1"
}

fail() {
    echo "ERROR: $*" >&2
    exit 1
}

cleanup() {
    if [[ -n "${BUILD_ROOT:-}" && -d "$BUILD_ROOT" ]]; then
        rm -rf -- "$BUILD_ROOT"
    fi
}

rollback() {
    local original_status="$1"

    echo
    echo "============================================================"
    echo "DEPLOYMENT FAILURE: ROLLBACK CHECK"
    echo "============================================================"

    set +e

    if [[ "$MIGRATIONS_APPLIED" -eq 1 ]]; then
        echo "WARNING: Database migrations were applied."
        echo "Automatic code rollback is disabled because the"
        echo "previous application version may not support the"
        echo "updated database schema."
        echo "Manual recovery is required."
        return
    fi

    if [[ "$FRONTEND_PUBLISHED" -eq 1 &&
          "$FRONTEND_BACKUP_CREATED" -eq 1 ]]; then

        echo "Restoring previous frontend..."

        if sudo rsync -a --delete \
            "$FRONTEND_BACKUP/" "$FRONTEND/"; then
            echo "Previous frontend restored."
        else
            echo "ERROR: Frontend restoration failed."
        fi
    fi

    if [[ "$BACKEND_SWITCHED" -eq 1 && -n "$OLD" ]]; then

        echo "Restoring previous backend release..."

        if sudo ln -sfn "$OLD" "$CURRENT.rollback" &&
           sudo mv -Tf "$CURRENT.rollback" "$CURRENT"; then

            if sudo systemctl restart "$SERVICE"; then
                echo "Previous backend release restored."
            else
                echo "ERROR: Previous backend restart failed."
            fi
        else
            echo "ERROR: Backend release restoration failed."
        fi
    fi

    echo
    echo "Rollback attempt completed."
    echo "Previous release: ${OLD:-UNKNOWN}"
    echo "Active release:"

    sudo readlink -f "$CURRENT" || true

    echo
    echo "Service status:"
    sudo systemctl status "$SERVICE" --no-pager -l || true

    return "$original_status"
}

on_error() {
    local status="$1"
    local line="$2"
    local command="$3"

    trap - ERR

    echo
    echo "============================================================"
    echo "DEPLOYMENT FAILED"
    echo "============================================================"
    echo "Stage: $STAGE"
    echo "Line: $line"
    echo "Exit code: $status"
    echo "Command: $command"

    if [[ "$ACTIVATION_STARTED" -eq 1 ]]; then
        rollback "$status" || true
    else
        echo "Activation has not started."
        echo "The active deployment has not been intentionally changed."
    fi

    echo
    echo "Failed release retained for investigation:"
    echo "${RELEASE:-NOT CREATED}"

    exit "$status"
}

trap 'on_error "$?" "$LINENO" "$BASH_COMMAND"' ERR
trap cleanup EXIT

# ------------------------------------------------------------
# INITIAL VALIDATION
# ------------------------------------------------------------

STAGE="INITIAL VALIDATION"

if [[ "$EUID" -eq 0 ]]; then
    fail "Run as fraud, not root."
fi

[[ "$(id -un)" == "fraud" ]] ||
    fail "Expected Linux user fraud."

[[ -d "$APP_DIR" ]] ||
    fail "Project directory not found: $APP_DIR"

cd "$APP_DIR"

command -v git >/dev/null ||
    fail "Git is not installed."

command -v sudo >/dev/null ||
    fail "sudo is not installed."

sudo -v

log "VERIFY DEPLOYMENT BRANCH"

BRANCH="$(git branch --show-current)"

[[ "$BRANCH" == "master" ]] ||
    fail "Expected master branch. Found: $BRANCH"

log "CHECK GENERATED BUILD METADATA"

if git ls-files --error-unmatch \
    frontend/tsconfig.tsbuildinfo >/dev/null 2>&1; then

    git restore -- frontend/tsconfig.tsbuildinfo
fi

log "VERIFY CLEAN WORKING TREE"

git status --short

if [[ -n "$(git status --porcelain)" ]]; then
    fail "Unexpected local changes. Commit or safely resolve them first."
fi

# ------------------------------------------------------------
# UPDATE SOURCE
# ------------------------------------------------------------

STAGE="SOURCE UPDATE"

log "FETCH APPROVED MASTER"

git fetch origin
git pull --ff-only origin master

[[ "$(git branch --show-current)" == "master" ]] ||
    fail "Branch changed unexpectedly."

if [[ -n "$(git status --porcelain)" ]]; then
    fail "Working tree is not clean after source update."
fi

COMMIT="$(git rev-parse HEAD)"

RELEASE_ID="$(date -u +%Y%m%d-%H%M%S)-$$"
RELEASE="$RELEASES_DIR/$RELEASE_ID"

log "DEPLOYMENT SOURCE"

git log -1 --oneline

echo "Commit: $COMMIT"
echo "Release: $RELEASE"

# ------------------------------------------------------------
# VERIFY SERVER CONFIGURATION
# ------------------------------------------------------------

STAGE="SERVER CONFIGURATION"

log "VERIFY SERVER DIRECTORIES"

sudo test -d "$RELEASES_DIR"
sudo test -d "$FRONTEND"
sudo test -d "$BACKUP_DIR"
sudo test -f "$MIGRATION_ENV"

log "VERIFY SERVICE"

sudo systemctl is-active --quiet "$SERVICE" ||
    fail "Existing backend service is not active."

sudo systemctl show "$SERVICE" -p User -p Group

log "VERIFY NGINX"

sudo nginx -t

log "VERIFY REQUIRED COMMANDS"

for cmd in npm node rsync curl; do
    command -v "$cmd" >/dev/null ||
        fail "Required command not found: $cmd"
done

# ------------------------------------------------------------
# IDENTIFY PREVIOUS RELEASE
# ------------------------------------------------------------

STAGE="PREVIOUS RELEASE VALIDATION"

log "IDENTIFY ACTIVE RELEASE"

OLD="$(sudo readlink -f "$CURRENT")"

[[ -n "$OLD" ]] ||
    fail "Could not resolve current release."

sudo test -f "$OLD/backend/app/main.py" ||
    fail "Previous backend source cannot be verified."

sudo test -f "$OLD/backend/requirements.txt" ||
    fail "Previous requirements file is missing."

echo "Previous release: $OLD"

# ------------------------------------------------------------
# CREATE RELEASE
# ------------------------------------------------------------

STAGE="RELEASE CREATION"

log "CREATE RELEASE DIRECTORY"

if sudo test -e "$RELEASE"; then
    fail "Release directory already exists: $RELEASE"
fi

sudo install -d -o fraud -g fraud -m 0755 "$RELEASE"

log "EXTRACT APPROVED SOURCE"

git archive "$COMMIT" |
    sudo tar -xf - -C "$RELEASE"

printf '%s\n' "$COMMIT" |
    sudo tee "$RELEASE/DEPLOYED_COMMIT" >/dev/null

sudo chown -R fraud:fraud "$RELEASE"

# The service account efmfir must be able to traverse and
# read the release. fraud does not need direct access through
# the root-owned /opt/efm-fir parent directory.

sudo chmod -R a+rX "$RELEASE"

log "VERIFY EXTRACTED SOURCE"

for file in \
    backend/app/main.py \
    backend/requirements.txt \
    frontend/package.json \
    frontend/package-lock.json
do
    if ! sudo test -f "$RELEASE/$file"; then
        fail "Required release file is missing: $file"
    fi

    echo "OK: $file"
done

DEPLOYED_COMMIT="$(sudo cat "$RELEASE/DEPLOYED_COMMIT")"

[[ "$DEPLOYED_COMMIT" == "$COMMIT" ]] ||
    fail "Release commit verification failed."

# ------------------------------------------------------------
# BACKEND ENVIRONMENT
# ------------------------------------------------------------

STAGE="BACKEND ENVIRONMENT"

log "COMPARE PYTHON REQUIREMENTS"

if ! sudo diff -u \
    "$OLD/backend/requirements.txt" \
    "$RELEASE/backend/requirements.txt"; then

    fail "Python requirements changed. Prepare and test a separate virtual environment before deployment."
fi

log "RESOLVE EXISTING VIRTUAL ENVIRONMENT"

OLD_VENV="$(sudo readlink -f "$OLD/backend/.venv")"

[[ -n "$OLD_VENV" ]] ||
    fail "Could not resolve previous virtual environment."

sudo test -x "$OLD_VENV/bin/uvicorn" ||
    fail "Uvicorn executable is missing."

sudo test -x "$OLD_VENV/bin/alembic" ||
    fail "Alembic executable is missing."

log "ATTACH EXISTING VIRTUAL ENVIRONMENT"

sudo ln -s "$OLD_VENV" "$RELEASE/backend/.venv"

sudo test -x "$RELEASE/backend/.venv/bin/uvicorn"
sudo test -x "$RELEASE/backend/.venv/bin/alembic"

log "VERIFY SERVICE ACCOUNT ACCESS"

sudo -u efmfir test -x /opt/efm-fir
sudo -u efmfir test -x "$RELEASE"
sudo -u efmfir test -r "$RELEASE/backend/app/main.py"
sudo -u efmfir test -r "$RELEASE/backend/.venv/bin/uvicorn"

# ------------------------------------------------------------
# DATABASE MIGRATION CHECK
# ------------------------------------------------------------

STAGE="DATABASE MIGRATION VALIDATION"

log "CHECK ALEMBIC HEADS AND CURRENT REVISION"

sudo bash -c '
    set -Eeuo pipefail
    cd "$1"
    set -a
    source "$2"
    set +a
    "$3" heads
    "$3" current
' _ "$RELEASE/backend" "$MIGRATION_ENV" \
    "$OLD_VENV/bin/alembic"

if [[ "$RUN_MIGRATIONS" == "YES" ]]; then

    log "VALIDATE APPROVED DATABASE BACKUP"

    [[ -n "$DB_BACKUP_FILE" ]] ||
        fail "DB_BACKUP_FILE is required when migrations are enabled."

    sudo test -s "$DB_BACKUP_FILE" ||
        fail "Database backup file is missing or empty."

    sudo pg_restore --list "$DB_BACKUP_FILE" >/dev/null ||
        fail "Database backup validation failed."

    log "APPLY APPROVED DATABASE MIGRATIONS"

    sudo bash -c '
        set -Eeuo pipefail
        cd "$1"
        set -a
        source "$2"
        set +a
        "$3" upgrade head
        "$3" current
    ' _ "$RELEASE/backend" "$MIGRATION_ENV" \
        "$OLD_VENV/bin/alembic"

    MIGRATIONS_APPLIED=1

else
    log "DATABASE MIGRATIONS DISABLED"
    echo "RUN_MIGRATIONS=$RUN_MIGRATIONS"
    echo "No database schema changes will be applied."
fi

# ------------------------------------------------------------
# FRONTEND BUILD
# ------------------------------------------------------------

STAGE="FRONTEND BUILD"

log "CREATE TEMPORARY BUILD DIRECTORY"

BUILD_ROOT="$(mktemp -d "$HOME/efm-fir-build.XXXXXX")"
BUILD_DIST="$BUILD_ROOT/frontend/dist"

log "EXTRACT FRONTEND SOURCE FROM APPROVED COMMIT"

mkdir -p "$BUILD_ROOT"

git archive "$COMMIT" frontend |
    tar -xf - -C "$BUILD_ROOT"

[[ -f "$BUILD_ROOT/frontend/package.json" ]] ||
    fail "Temporary frontend package.json is missing."

[[ -f "$BUILD_ROOT/frontend/package-lock.json" ]] ||
    fail "Temporary frontend package-lock.json is missing."

cd "$BUILD_ROOT/frontend"

log "INSTALL FRONTEND DEPENDENCIES"

npm ci --no-audit --no-fund

log "BUILD FRONTEND"

npm run build

[[ -s "$BUILD_DIST/index.html" ]] ||
    fail "Frontend build did not generate dist/index.html."

log "VERIFY FRONTEND BUILD"

ls -lah "$BUILD_DIST"

# ------------------------------------------------------------
# FINAL PRE-ACTIVATION VALIDATION
# ------------------------------------------------------------

STAGE="PRE-ACTIVATION VALIDATION"

cd "$APP_DIR"

log "VERIFY RELEASE SOURCE"

sudo test -f "$RELEASE/backend/app/main.py"
sudo test -f "$RELEASE/frontend/package.json"
sudo test -x "$RELEASE/backend/.venv/bin/uvicorn"

log "VERIFY SERVICE ACCOUNT CAN READ RELEASE"

sudo -u efmfir test -r "$RELEASE/backend/app/main.py"
sudo -u efmfir test -r "$RELEASE/backend/.venv/bin/uvicorn"

log "VERIFY FRONTEND DESTINATION"

sudo test -d "$FRONTEND"
sudo test -w "$FRONTEND"

log "VERIFY NGINX CONFIGURATION"

sudo nginx -t

log "VERIFY ACTIVE RELEASE HAS NOT CHANGED"

ACTIVE_NOW="$(sudo readlink -f "$CURRENT")"

[[ "$ACTIVE_NOW" == "$OLD" ]] ||
    fail "Active release changed during deployment. Expected $OLD, found $ACTIVE_NOW."

log "VERIFY BACKEND IS STILL HEALTHY"

sudo systemctl is-active --quiet "$SERVICE"

curl --fail --silent --show-error "$HEALTH_URL"

echo

# ------------------------------------------------------------
# FRONTEND BACKUP
# ------------------------------------------------------------

STAGE="FRONTEND BACKUP"

FRONTEND_BACKUP="$BACKUP_DIR/frontend_before_$RELEASE_ID"

log "BACK UP CURRENT FRONTEND"

sudo install -d -m 0750 -o root -g efmfir "$BACKUP_DIR"

sudo cp -a "$FRONTEND" "$FRONTEND_BACKUP"

sudo test -s "$FRONTEND_BACKUP/index.html"

FRONTEND_BACKUP_CREATED=1

echo "Frontend backup: $FRONTEND_BACKUP"

# ------------------------------------------------------------
# ACTIVATION
# ------------------------------------------------------------

STAGE="DEPLOYMENT ACTIVATION"
ACTIVATION_STARTED=1

log "PUBLISH NEW FRONTEND"

sudo rsync -a --delete \
    "$BUILD_DIST/" "$FRONTEND/"

sudo test -s "$FRONTEND/index.html"

FRONTEND_PUBLISHED=1

log "VERIFY NEW FRONTEND FILES"

sudo find "$FRONTEND" -maxdepth 1 -type f -printf '%f\n'

# ------------------------------------------------------------
# BACKEND RELEASE SWITCH
# ------------------------------------------------------------

log "SWITCH BACKEND RELEASE"

sudo ln -sfn "$RELEASE" "$CURRENT.next"

sudo mv -Tf "$CURRENT.next" "$CURRENT"

BACKEND_SWITCHED=1

[[ "$(sudo readlink -f "$CURRENT")" == "$RELEASE" ]] ||
    fail "Backend release switch verification failed."

# ------------------------------------------------------------
# RESTART SERVICE
# ------------------------------------------------------------

log "RESTART EFM-FIR BACKEND"

sudo systemctl restart "$SERVICE"

log "WAIT FOR BACKEND SERVICE"

SERVICE_OK=0

for attempt in {1..15}; do

    if sudo systemctl is-active --quiet "$SERVICE"; then
        SERVICE_OK=1
        break
    fi

    sleep 2
done

[[ "$SERVICE_OK" -eq 1 ]] ||
    fail "Backend systemd service did not become active."

# ------------------------------------------------------------
# HEALTH CHECKS
# ------------------------------------------------------------

STAGE="POST-DEPLOYMENT HEALTH CHECKS"

log "VERIFY BACKEND HEALTH"

HEALTH_OK=0

for attempt in {1..15}; do

    if curl --fail --silent "$HEALTH_URL"; then
        HEALTH_OK=1
        break
    fi

    sleep 3
done

[[ "$HEALTH_OK" -eq 1 ]] ||
    fail "Backend health endpoint failed."

echo

log "VERIFY DATABASE HEALTH"

curl --fail --silent --show-error "$DB_HEALTH_URL"

echo

log "VERIFY FRONTEND HTTP RESPONSE"

FRONTEND_OK=0

for attempt in {1..10}; do

    if curl --fail --silent --show-error \
        --output /dev/null "$FRONTEND_URL"; then
        FRONTEND_OK=1
        break
    fi

    sleep 2
done

[[ "$FRONTEND_OK" -eq 1 ]] ||
    fail "Frontend HTTP health check failed."

log "VERIFY NGINX"

sudo nginx -t

log "VERIFY BACKEND SERVICE"

sudo systemctl is-active "$SERVICE"

log "VERIFY ACTIVE RELEASE"

ACTIVE_FINAL="$(sudo readlink -f "$CURRENT")"

[[ "$ACTIVE_FINAL" == "$RELEASE" ]] ||
    fail "Active release does not match the deployed release."

sudo cat "$CURRENT/DEPLOYED_COMMIT"

# ------------------------------------------------------------
# DEPLOYMENT SUCCESS
# ------------------------------------------------------------

STAGE="DEPLOYMENT COMPLETE"

log "DEPLOYMENT SUCCESSFUL"

echo "Application: EFM-FIR UAT"
echo "Branch: master"
echo "Commit: $COMMIT"
echo "Release: $RELEASE"
echo "Previous release: $OLD"
echo "Frontend backup: $FRONTEND_BACKUP"
echo "Database migrations applied: $MIGRATIONS_APPLIED"
echo "Backend service: ACTIVE"
echo "Backend health: OK"
echo "Database health: OK"
echo "Frontend health: OK"
echo "Nginx configuration: OK"

echo
echo "The previous release has been retained:"
echo "$OLD"

echo
echo "Deployment completed successfully."

# Disable rollback after all health checks pass.
ACTIVATION_STARTED=0
trap - ERR