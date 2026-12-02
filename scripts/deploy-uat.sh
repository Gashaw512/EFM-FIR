#!/usr/bin/env bash
set -Eeuo pipefail
umask 027

# EFM-FIR UAT deployment: FastAPI/systemd, Nginx static frontend, host PostgreSQL.
# Run as fraud. Database changes require the explicit RUN_MIGRATIONS=YES setting.

APP_DIR="/home/fraud/EFM-FIR"
RELEASES_DIR="/opt/efm-fir/releases"
CURRENT="/opt/efm-fir/current"
FRONTEND="/var/www/efm-fir"
BACKUP_DIR="/var/backups/efm-fir"
DB_BACKUP_DIR="/var/backups/efm-fir-postgres"
MIGRATION_ENV="/etc/efm-fir/migration.env"
SERVICE="efm-fir"
SERVICE_USER="efmfir"
SERVICE_GROUP="efmfir"
NGINX_USER="www-data"
DATABASE_NAME="efm_fir"
HEALTH_URL="http://127.0.0.1:8000/api/health"
DB_HEALTH_URL="http://127.0.0.1:8000/api/health/db"
FRONTEND_URL="http://172.16.23.22:8081"

RUN_MIGRATIONS="${RUN_MIGRATIONS:-NO}"

RELEASE=""
RELEASE_ID=""
OLD=""
OLD_VENV=""
BUILD_ROOT=""
BUILD_DIST=""
FRONTEND_BACKUP=""
COMMIT=""
STAGE="INITIAL VALIDATION"

ACTIVATION_STARTED=0
FRONTEND_BACKUP_CREATED=0
FRONTEND_PUBLISH_ATTEMPTED=0
BACKEND_SWITCH_ATTEMPTED=0
MIGRATION_ATTEMPTED=0
MIGRATION_APPLIED=0

log() { printf '\n=== %s ===\n' "$1"; }

cleanup() {
    if [[ -n "$BUILD_ROOT" && -d "$BUILD_ROOT" ]]; then
        rm -rf -- "$BUILD_ROOT"
    fi
}

verify_frontend_permissions() {
    local inaccessible
    sudo -u "$NGINX_USER" test -x /var
    sudo -u "$NGINX_USER" test -x /var/www
    sudo -u "$NGINX_USER" test -x "$FRONTEND"
    sudo -u "$NGINX_USER" test -x "$FRONTEND/assets"
    sudo -u "$NGINX_USER" test -r "$FRONTEND/index.html"
    inaccessible="$(sudo -u "$NGINX_USER" find "$FRONTEND" -type d ! -executable -print -quit)"
    if [[ -n "$inaccessible" ]]; then
        echo "ERROR: Nginx cannot traverse every frontend directory." >&2
        return 1
    fi
    inaccessible="$(sudo -u "$NGINX_USER" find "$FRONTEND" -type f ! -readable -print -quit)"
    if [[ -n "$inaccessible" ]]; then
        echo "ERROR: Nginx cannot read every frontend file." >&2
        return 1
    fi
}

set_frontend_permissions() {
    sudo chgrp -R www-data "$FRONTEND"
    sudo find "$FRONTEND" -type d -exec chmod 0750 {} +
    sudo find "$FRONTEND" -type f -exec chmod 0640 {} +
    verify_frontend_permissions
}

verify_frontend_http() {
    local html asset asset_url code js_seen=0 css_seen=0
    html="$(curl --fail --silent --show-error "$FRONTEND_URL/")" || return 1
    [[ -n "$html" ]] || { echo "ERROR: Frontend returned an empty index.html." >&2; return 1; }

    while IFS= read -r asset; do
        [[ -n "$asset" ]] || continue
        if [[ "$asset" == /* ]]; then
            asset_url="${FRONTEND_URL%/}$asset"
        else
            asset_url="${FRONTEND_URL%/}/$asset"
        fi
        code="$(curl --silent --show-error --output /dev/null --write-out '%{http_code}' "$asset_url")" || return 1
        [[ "$code" == "200" ]] || { echo "ERROR: Frontend asset returned HTTP $code: $asset" >&2; return 1; }
        case "$asset" in
            *.js|*.js\?*) js_seen=1 ;;
            *.css|*.css\?*) css_seen=1 ;;
        esac
    done < <(printf '%s' "$html" | grep -oE '(src|href)="[^"]+\.(js|css)(\?[^" ]*)?"' | cut -d '"' -f 2)

    [[ "$js_seen" -eq 1 ]] || { echo "ERROR: No generated JavaScript asset was found in frontend index.html." >&2; return 1; }
    [[ "$css_seen" -eq 1 ]] || { echo "ERROR: No generated CSS asset was found in frontend index.html." >&2; return 1; }
}

rollback() {
    local original_status="$1"
    echo
    echo "============================================================"
    echo "DEPLOYMENT FAILURE: ROLLBACK CHECK"
    echo "============================================================"
    set +e

    if [[ "$MIGRATION_ATTEMPTED" -eq 1 || "$MIGRATION_APPLIED" -eq 1 ]]; then
        echo "A database migration was attempted (attempted=$MIGRATION_ATTEMPTED, applied=$MIGRATION_APPLIED)."
        echo "Automatic application-code rollback is skipped because schema compatibility is not established."
        echo "Inspect the database revision, active release, and preserved backup before recovery."
    else
        if [[ "$FRONTEND_PUBLISH_ATTEMPTED" -eq 1 ]]; then
            if [[ "$FRONTEND_BACKUP_CREATED" -eq 1 && -d "$FRONTEND_BACKUP" ]]; then
                echo "Restoring previous frontend..."
                if sudo rsync -a --delete "$FRONTEND_BACKUP/" "$FRONTEND/"; then
                    set_frontend_permissions && verify_frontend_http
                    if [[ $? -eq 0 ]]; then echo "Previous frontend restored and verified."; else echo "ERROR: Restored frontend verification failed."; fi
                else
                    echo "ERROR: Frontend restoration failed."
                fi
            else
                echo "ERROR: Frontend publication was attempted but no verified backup is available."
            fi
        fi

        if [[ "$BACKEND_SWITCH_ATTEMPTED" -eq 1 && -n "$OLD" ]]; then
            echo "Restoring previous backend release..."
            if sudo ln -sfn "$OLD" "$CURRENT.rollback" && sudo mv -Tf "$CURRENT.rollback" "$CURRENT"; then
                if sudo systemctl restart "$SERVICE"; then
                    if sudo systemctl is-active --quiet "$SERVICE" && curl --fail --silent --show-error "$HEALTH_URL" >/dev/null; then
                        echo "Previous backend release restored and healthy."
                    else
                        echo "ERROR: Previous backend was restored but health verification failed."
                    fi
                else
                    echo "ERROR: Previous backend restart failed."
                fi
            else
                echo "ERROR: Previous backend release restoration failed."
            fi
        fi
    fi

    echo "Preserved previous release: ${OLD:-UNKNOWN}"
    echo "Preserved frontend backup: ${FRONTEND_BACKUP:-NOT CREATED}"
    echo "Migration attempted: $MIGRATION_ATTEMPTED; migration applied: $MIGRATION_APPLIED"
    sudo readlink -f "$CURRENT" || true
    sudo systemctl status "$SERVICE" --no-pager -l || true
    return "$original_status"
}

fail() {
    local status=1
    echo "ERROR: $*" >&2
    echo "Migration attempted: $MIGRATION_ATTEMPTED; migration applied: $MIGRATION_APPLIED" >&2
    if [[ "$MIGRATION_ATTEMPTED" -eq 1 ]]; then
        echo "Do not switch application versions automatically; inspect the database revision and preserved backup." >&2
    fi
    if [[ "$ACTIVATION_STARTED" -eq 1 ]]; then
        trap - ERR
        rollback "$status" || true
    fi
    exit "$status"
}

on_error() {
    local status="$1" line="$2" command="$3"
    trap - ERR
    echo >&2
    echo "DEPLOYMENT FAILED: stage=$STAGE line=$line exit=$status command=$command" >&2
    echo "Migration attempted: $MIGRATION_ATTEMPTED; migration applied: $MIGRATION_APPLIED" >&2
    if [[ "$ACTIVATION_STARTED" -eq 1 ]]; then rollback "$status" || true; else echo "Activation has not started." >&2; fi
    echo "Failed release retained for investigation: ${RELEASE:-NOT CREATED}" >&2
    exit "$status"
}

trap 'on_error "$?" "$LINENO" "$BASH_COMMAND"' ERR
trap cleanup EXIT

# ------------------------------------------------------------
# INITIAL VALIDATION AND DEPLOYMENT LOCK
# ------------------------------------------------------------
STAGE="INITIAL VALIDATION"
[[ "$EUID" -ne 0 ]] || fail "Run as fraud, not root."
[[ "$(id -un)" == "fraud" ]] || fail "Expected Linux user fraud."
[[ "$RUN_MIGRATIONS" == "YES" || "$RUN_MIGRATIONS" == "NO" ]] || fail "RUN_MIGRATIONS accepts only YES or NO."
[[ -d "$APP_DIR" ]] || fail "Project directory not found: $APP_DIR"
cd "$APP_DIR"
command -v git >/dev/null || fail "Git is not installed."
command -v sudo >/dev/null || fail "sudo is not installed."
command -v flock >/dev/null || fail "flock is required for deployment locking."

LOCK_DIR="$HOME/.cache/efm-fir"
install -d -m 0700 "$LOCK_DIR"
exec 9>"$LOCK_DIR/deploy-uat.lock"
flock -n 9 || fail "Another UAT deployment is already running."

sudo -v
[[ "$(git branch --show-current)" == "master" ]] || fail "Expected master branch."
if [[ -n "$(git status --porcelain)" ]]; then
    git status --short
    fail "Working tree is dirty. Resolve or preserve local changes before deployment; nothing was discarded."
fi

# ------------------------------------------------------------
# UPDATE APPROVED SOURCE (fast-forward only)
# ------------------------------------------------------------
STAGE="SOURCE UPDATE"
git fetch origin
git pull --ff-only origin master
[[ "$(git branch --show-current)" == "master" ]] || fail "Branch changed unexpectedly."
[[ -z "$(git status --porcelain)" ]] || fail "Working tree changed during source update."
COMMIT="$(git rev-parse HEAD)"
RELEASE_ID="$(date -u +%Y%m%d-%H%M%S)-$$"
RELEASE="$RELEASES_DIR/$RELEASE_ID"
log "DEPLOYMENT SOURCE"
git log -1 --oneline
echo "Commit: $COMMIT"
echo "Release: $RELEASE"

# ------------------------------------------------------------
# HOST AND CURRENT RELEASE PRECHECKS
# ------------------------------------------------------------
STAGE="SERVER CONFIGURATION"
for path in "$RELEASES_DIR" "$FRONTEND" "$BACKUP_DIR"; do sudo test -d "$path" || fail "Required directory is missing: $path"; done
sudo test -f "$MIGRATION_ENV" || fail "Migration environment file is missing: $MIGRATION_ENV"
sudo systemctl is-active --quiet "$SERVICE" || fail "Existing backend service is not active."
sudo systemctl show "$SERVICE" -p User -p Group
sudo nginx -t
for cmd in npm node rsync curl awk grep cut find sed pg_dump pg_restore; do command -v "$cmd" >/dev/null || fail "Required command not found: $cmd"; done

STAGE="PREVIOUS RELEASE VALIDATION"
OLD="$(sudo readlink -f "$CURRENT")"
[[ -n "$OLD" ]] || fail "Could not resolve current release."
sudo test -f "$OLD/backend/app/main.py" || fail "Previous backend source cannot be verified."
sudo test -f "$OLD/backend/requirements.txt" || fail "Previous requirements file is missing."
OLD_VENV="$(sudo readlink -f "$OLD/backend/.venv")"
[[ -n "$OLD_VENV" ]] || fail "Could not resolve previous virtual environment."
sudo test -x "$OLD_VENV/bin/uvicorn" || fail "Uvicorn executable is missing."
sudo test -x "$OLD_VENV/bin/alembic" || fail "Alembic executable is missing."
sudo -u "$SERVICE_USER" test -x "$OLD_VENV/bin/uvicorn" || fail "Backend service account cannot execute the shared virtual environment."

# ------------------------------------------------------------
# CREATE RELEASE FROM THE APPROVED COMMIT
# ------------------------------------------------------------
STAGE="RELEASE CREATION"
sudo test ! -e "$RELEASE" || fail "Release directory already exists: $RELEASE"
sudo install -d -o fraud -g "$SERVICE_GROUP" -m 0750 "$RELEASE"
git archive "$COMMIT" | sudo tar -xf - -C "$RELEASE"
printf '%s\n' "$COMMIT" | sudo tee "$RELEASE/DEPLOYED_COMMIT" >/dev/null
sudo chown -R fraud:"$SERVICE_GROUP" "$RELEASE"
sudo find "$RELEASE" -type d -exec chmod 0750 {} +
sudo find "$RELEASE" -type f -perm /111 -exec chmod 0750 {} +
sudo find "$RELEASE" -type f ! -perm /111 -exec chmod 0640 {} +

for file in backend/app/main.py backend/requirements.txt frontend/package.json frontend/package-lock.json; do
    sudo test -f "$RELEASE/$file" || fail "Required release file is missing: $file"
done
[[ "$(sudo cat "$RELEASE/DEPLOYED_COMMIT")" == "$COMMIT" ]] || fail "Release commit verification failed."

# Keep the existing shared virtual environment unchanged.
STAGE="BACKEND ENVIRONMENT"
if ! sudo diff -u "$OLD/backend/requirements.txt" "$RELEASE/backend/requirements.txt"; then
    fail "Python requirements changed. Prepare and test a separate virtual environment before deployment."
fi
sudo ln -s "$OLD_VENV" "$RELEASE/backend/.venv"
sudo chown -h fraud:"$SERVICE_GROUP" "$RELEASE/backend/.venv"
sudo -u "$SERVICE_USER" test -x "$RELEASE"
sudo -u "$SERVICE_USER" test -x "$RELEASE/backend"
sudo -u "$SERVICE_USER" test -r "$RELEASE/backend/app/main.py"
sudo -u "$SERVICE_USER" test -x "$RELEASE/backend/.venv/bin/uvicorn"
sudo -u "$SERVICE_USER" test -x "$RELEASE/backend/.venv/bin/alembic"

# ------------------------------------------------------------
# FRONTEND BUILD, ISOLATED FROM ACTIVE DOCUMENT ROOT
# ------------------------------------------------------------
STAGE="FRONTEND BUILD"
BUILD_ROOT="$(mktemp -d "$HOME/efm-fir-build.XXXXXX")"
BUILD_DIST="$BUILD_ROOT/frontend/dist"
mkdir -p "$BUILD_ROOT"
git archive "$COMMIT" frontend | tar -xf - -C "$BUILD_ROOT"
[[ -s "$BUILD_ROOT/frontend/package.json" && -s "$BUILD_ROOT/frontend/package-lock.json" ]] || fail "Frontend package files are missing from the approved commit."
cd "$BUILD_ROOT/frontend"
npm ci --no-audit --no-fund
npm run build
[[ -s "$BUILD_DIST/index.html" ]] || fail "Frontend build did not generate dist/index.html."
mapfile -t GENERATED_ASSETS < <(find "$BUILD_DIST/assets" -maxdepth 1 -type f \( -name '*.js' -o -name '*.css' \) -print 2>/dev/null)
[[ "${#GENERATED_ASSETS[@]}" -ge 2 ]] || fail "Frontend build did not generate JavaScript and CSS assets."
grep -qE '(src|href)="[^"]+\.js"' "$BUILD_DIST/index.html" || fail "Built index.html does not reference JavaScript."
grep -qE '(src|href)="[^"]+\.css"' "$BUILD_DIST/index.html" || fail "Built index.html does not reference CSS."

# ------------------------------------------------------------
# PRE-ACTIVATION VALIDATION AND DATABASE REVISION CHECK
# ------------------------------------------------------------
STAGE="PRE-ACTIVATION VALIDATION"
cd "$APP_DIR"
[[ "$(sudo readlink -f "$CURRENT")" == "$OLD" ]] || fail "Active release changed during deployment."
sudo systemctl is-active --quiet "$SERVICE" || fail "Backend service became inactive before activation."
curl --fail --silent --show-error "$HEALTH_URL" >/dev/null || fail "Backend health check failed before activation."
sudo nginx -t

STAGE="DATABASE REVISION CHECK"
log "CHECK ALEMBIC HEADS AND DATABASE REVISION"
run_alembic() {
    sudo bash -c '
    set -Eeuo pipefail
    cd "$1"
    set -a
    if ! source "$2" >/dev/null 2>&1; then
        echo "Could not load the protected migration environment." >&2
        exit 1
    fi
    set +a
    shift 2
    "$@"
    ' _ "$RELEASE/backend" "$MIGRATION_ENV" "$OLD_VENV/bin/alembic" "$@"
}

extract_revision_ids() {
    awk '
        {
            line=$0
            sub(/^[[:space:]]+/, "", line)
            if (line !~ /^[[:alnum:]_.-]+([[:space:]]|$)/) next
            revision=line
            sub(/[[:space:]].*$/, "", revision)
            suffix=substr(line, length(revision) + 1)
            if (suffix == "" || suffix ~ /^[[:space:]]+(\([^)]*\))?[[:space:]]*$/) print revision
        }
    ' | sort -u
}

HEAD_OUTPUT="$(run_alembic heads)"
CURRENT_OUTPUT="$(run_alembic current)"
HISTORY_OUTPUT="$(run_alembic history --verbose)"
HEADS="$(printf '%s\n' "$HEAD_OUTPUT" | extract_revision_ids)"
CURRENT_REVISIONS="$(printf '%s\n' "$CURRENT_OUTPUT" | extract_revision_ids)"
if [[ -z "$HEADS" ]]; then
    if [[ -z "$HEAD_OUTPUT" ]]; then
        fail "Alembic heads returned no output; no application migration head can be verified."
    fi
    fail "Alembic heads returned output but no valid revision ID was recognized. Check the deployment's Alembic output format."
fi
[[ "$(printf '%s\n' "$HEADS" | wc -l)" -eq 1 ]] || fail "Expected exactly one Alembic head; resolve multiple heads before deployment."
if [[ -z "$CURRENT_REVISIONS" ]]; then
    if [[ -z "$CURRENT_OUTPUT" ]]; then
        fail "Alembic current returned no output; exactly one database revision is required."
    fi
    fail "Alembic current returned output but no valid revision ID was recognized. Check the deployment's Alembic output format."
fi
[[ "$(printf '%s\n' "$CURRENT_REVISIONS" | wc -l)" -eq 1 ]] || fail "The database has multiple current Alembic revisions; resolve the migration state before deployment."

TARGET_HEAD="$HEADS"
CURRENT_REVISION="$CURRENT_REVISIONS"
echo "Application migration head: $TARGET_HEAD"
echo "Database current revision: $CURRENT_REVISION"
HISTORY_MAP="$(printf '%s\n' "$HISTORY_OUTPUT" | awk '
    /^[[:space:]]*Rev:/ {
        revision=$2
        if (revision !~ /^[[:alnum:]_.-]+$/) revision=""
        next
    }
    /^[[:space:]]*Parent:/ {
        if (revision == "") next
        parents=$2
        for (i=3; i<=NF; i++) parents=parents " " $i
        gsub(/,/, " ", parents)
        if (parents != "<base>" && parents !~ /^([[:alnum:]_.-]+[[:space:]]*)+$/) next
        print revision "|" parents
    }
')"
declare -A ALEMBIC_PARENTS=()
while IFS='|' read -r revision parents; do
    [[ -n "$revision" ]] || continue
    ALEMBIC_PARENTS["$revision"]="$parents"
done <<< "$HISTORY_MAP"

[[ -n "${ALEMBIC_PARENTS[$CURRENT_REVISION]+present}" ]] ||
    fail "Database revision $CURRENT_REVISION is not present in this application's migration history."
[[ -n "${ALEMBIC_PARENTS[$TARGET_HEAD]+present}" ]] ||
    fail "Target migration head $TARGET_HEAD is not present in the application's migration history."

declare -A VISITED_REVISIONS=()
REVISION_QUEUE=("$TARGET_HEAD")
CURRENT_IS_ANCESTOR=0
while ((${#REVISION_QUEUE[@]} > 0)); do
    revision="${REVISION_QUEUE[0]}"
    REVISION_QUEUE=("${REVISION_QUEUE[@]:1}")
    [[ -n "${VISITED_REVISIONS[$revision]+visited}" ]] && continue
    VISITED_REVISIONS["$revision"]=1
    if [[ "$revision" == "$CURRENT_REVISION" ]]; then
        CURRENT_IS_ANCESTOR=1
        break
    fi
    for parent in ${ALEMBIC_PARENTS[$revision]}; do
        [[ -n "$parent" && "$parent" != "<base>" ]] && REVISION_QUEUE+=("$parent")
    done
done
[[ "$CURRENT_IS_ANCESTOR" -eq 1 ]] ||
    fail "Database revision $CURRENT_REVISION is not an ancestor of target head $TARGET_HEAD; the migration path is incompatible."

DATABASE_BEHIND=0
if [[ "$CURRENT_REVISION" != "$TARGET_HEAD" ]]; then DATABASE_BEHIND=1; fi
if [[ "$RUN_MIGRATIONS" == "NO" && "$DATABASE_BEHIND" -eq 1 ]]; then
    fail "Database revision is behind the approved application's Alembic head. No activation occurred. Obtain migration approval and rerun with RUN_MIGRATIONS=YES."
fi

# Create and validate a fresh protected PostgreSQL backup before any migration.
if [[ "$RUN_MIGRATIONS" == "YES" && "$DATABASE_BEHIND" -eq 1 ]]; then
    STAGE="DATABASE BACKUP"
    BACKUP_NAME="efm_fir_uat_$(date -u +%Y%m%d-%H%M%S)_$$.dump"
    DB_BACKUP_FILE="$DB_BACKUP_DIR/$BACKUP_NAME"
    sudo install -d -o postgres -g postgres -m 0700 "$DB_BACKUP_DIR"
    log "CREATE FRESH POSTGRESQL BACKUP"
    sudo -u postgres pg_dump --format=custom --dbname="$DATABASE_NAME" --file="$DB_BACKUP_FILE"
    sudo chown postgres:postgres "$DB_BACKUP_FILE"
    sudo chmod 0600 "$DB_BACKUP_FILE"
    sudo -u postgres pg_restore --list "$DB_BACKUP_FILE" >/dev/null || fail "Fresh PostgreSQL backup validation failed."
    echo "Validated database backup: $DB_BACKUP_FILE"
fi

# Preserve a verified copy of the current frontend before any database change.
STAGE="FRONTEND BACKUP"
FRONTEND_BACKUP="$BACKUP_DIR/frontend_before_$RELEASE_ID"
sudo install -d -m 0750 -o root -g "$SERVICE_GROUP" "$BACKUP_DIR"
sudo cp -a "$FRONTEND" "$FRONTEND_BACKUP"
sudo test -s "$FRONTEND_BACKUP/index.html" || fail "Previous frontend backup is incomplete."
FRONTEND_BACKUP_CREATED=1

# Migrations run only after build and non-database pre-activation checks.
if [[ "$RUN_MIGRATIONS" == "YES" && "$DATABASE_BEHIND" -eq 1 ]]; then
    STAGE="DATABASE MIGRATION"
    log "APPLY APPROVED DATABASE MIGRATIONS"
    MIGRATION_ATTEMPTED=1
    sudo bash -c '
        set -Eeuo pipefail
        cd "$1"
        set -a
        source "$2"
        set +a
        "$3" upgrade head
    ' _ "$RELEASE/backend" "$MIGRATION_ENV" "$OLD_VENV/bin/alembic"
    MIGRATION_APPLIED=1
    FINAL_REVISION="$(sudo bash -c '
        set -Eeuo pipefail
        cd "$1"
        set -a
        source "$2"
        set +a
        "$3" current
    ' _ "$RELEASE/backend" "$MIGRATION_ENV" "$OLD_VENV/bin/alembic")"
    FINAL_REVISIONS="$(printf '%s\n' "$FINAL_REVISION" | awk '$1 ~ /^[[:alnum:]_]+$/ { print $1 }' | sort -u)"
    [[ "$FINAL_REVISIONS" == "$HEADS" ]] || fail "Database revision after migration does not match the application head."
elif [[ "$RUN_MIGRATIONS" == "YES" ]]; then
    echo "Database is already at the application head; no migration was needed."
fi

# ------------------------------------------------------------
# ACTIVATION
# ------------------------------------------------------------
STAGE="DEPLOYMENT ACTIVATION"
ACTIVATION_STARTED=1

log "PUBLISH FRONTEND"
FRONTEND_PUBLISH_ATTEMPTED=1
sudo rsync -a --delete "$BUILD_DIST/" "$FRONTEND/"
set_frontend_permissions
sudo test -s "$FRONTEND/index.html"

log "SWITCH BACKEND RELEASE"
BACKEND_SWITCH_ATTEMPTED=1
sudo ln -sfn "$RELEASE" "$CURRENT.next"
sudo mv -Tf "$CURRENT.next" "$CURRENT"
[[ "$(sudo readlink -f "$CURRENT")" == "$RELEASE" ]] || fail "Backend release switch verification failed."

log "RESTART BACKEND SERVICE"
sudo systemctl restart "$SERVICE"
SERVICE_OK=0
for attempt in {1..15}; do
    if sudo systemctl is-active --quiet "$SERVICE"; then SERVICE_OK=1; break; fi
    sleep 2
done
[[ "$SERVICE_OK" -eq 1 ]] || fail "Backend service did not become active."

# ------------------------------------------------------------
# POST-ACTIVATION VALIDATION
# ------------------------------------------------------------
STAGE="POST-DEPLOYMENT HEALTH CHECKS"
log "VERIFY NGINX AND BACKEND"
sudo nginx -t
sudo systemctl is-active --quiet nginx || fail "Nginx is not active."
sudo systemctl is-active --quiet "$SERVICE" || fail "Backend service is not active."
curl --fail --silent --show-error "$HEALTH_URL" || fail "Backend health endpoint failed."
echo
curl --fail --silent --show-error "$DB_HEALTH_URL" || fail "Database health endpoint failed."
echo

log "VERIFY FRONTEND PERMISSIONS AND PAGE ASSETS"
verify_frontend_permissions || fail "Nginx cannot read the deployed frontend."
verify_frontend_http || fail "Frontend page or generated assets did not return HTTP 200 at $FRONTEND_URL."

log "VERIFY ACTIVE RELEASE"
[[ "$(sudo readlink -f "$CURRENT")" == "$RELEASE" ]] || fail "Active release does not match the deployed release."
[[ "$(sudo cat "$CURRENT/DEPLOYED_COMMIT")" == "$COMMIT" ]] || fail "Active release commit does not match the approved commit."

STAGE="DEPLOYMENT COMPLETE"
log "DEPLOYMENT SUCCESSFUL"
echo "Application: EFM-FIR UAT"
echo "Branch: master"
echo "Commit: $COMMIT"
echo "Release: $RELEASE"
echo "Previous release retained: $OLD"
echo "Frontend backup retained: $FRONTEND_BACKUP"
echo "Migration attempted: $MIGRATION_ATTEMPTED"
echo "Migration applied: $MIGRATION_APPLIED"
echo "Backend, database, Nginx, frontend HTML and generated assets: verified"

ACTIVATION_STARTED=0
trap - ERR
