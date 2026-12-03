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
BACKEND_READY_ATTEMPTS=20
BACKEND_READY_INTERVAL=2
HEALTH_REQUEST_TIMEOUT=3
DATABASE_READY_ATTEMPTS=5

RUN_MIGRATIONS="${RUN_MIGRATIONS:-NO}"

RELEASE=""
RELEASE_ID=""
OLD=""
OLD_VENV=""
BUILD_ROOT=""
BUILD_DIST=""
FRONTEND_BACKUP=""
FRONTEND_BACKUP_CHECKSUM=""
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
    sudo -u "$NGINX_USER" test -x /var || { echo "ERROR: Nginx cannot traverse /var." >&2; return 1; }
    sudo -u "$NGINX_USER" test -x /var/www || { echo "ERROR: Nginx cannot traverse /var/www." >&2; return 1; }
    sudo -u "$NGINX_USER" test -x "$FRONTEND" || { echo "ERROR: Nginx cannot traverse the frontend directory." >&2; return 1; }
    sudo -u "$NGINX_USER" test -x "$FRONTEND/assets" || { echo "ERROR: Nginx cannot traverse the frontend assets directory." >&2; return 1; }
    sudo -u "$NGINX_USER" test -r "$FRONTEND/index.html" || { echo "ERROR: Nginx cannot read frontend index.html." >&2; return 1; }
    inaccessible="$(sudo -u "$NGINX_USER" find "$FRONTEND" -type d ! -executable -print -quit)" || return 1
    if [[ -n "$inaccessible" ]]; then
        echo "ERROR: Nginx cannot traverse every frontend directory." >&2
        return 1
    fi
    inaccessible="$(sudo -u "$NGINX_USER" find "$FRONTEND" -type f ! -readable -print -quit)" || return 1
    if [[ -n "$inaccessible" ]]; then
        echo "ERROR: Nginx cannot read every frontend file." >&2
        return 1
    fi
}

set_frontend_permissions() {
    sudo chgrp -R www-data "$FRONTEND" || return 1
    sudo find "$FRONTEND" -type d -exec chmod 0750 {} + || return 1
    sudo find "$FRONTEND" -type f -exec chmod 0640 {} + || return 1
    verify_frontend_permissions || return 1
}

# Validate the built/preserved frontend without depending on Nginx. This is used
# before a backup is trusted and again before a backup is restored.
verify_frontend_tree() {
    local root="$1" html asset asset_path asset_file js_seen=0 css_seen=0
    sudo test -s "$root/index.html" || { echo "ERROR: Frontend index is missing or empty: $root/index.html" >&2; return 1; }
    html="$(sudo cat "$root/index.html")" || return 1

    while IFS= read -r asset; do
        [[ -n "$asset" ]] || continue
        asset_path="${asset%%\?*}"
        [[ "$asset_path" != *"://"* && "/$asset_path/" != *"/../"* ]] || {
            echo "ERROR: Frontend index contains an unsafe asset path." >&2
            return 1
        }
        asset_file="$root/${asset_path#/}"
        sudo test -s "$asset_file" || {
            echo "ERROR: Referenced frontend asset is missing or empty: $asset_path" >&2
            return 1
        }
        case "$asset_path" in
            *.js) js_seen=1 ;;
            *.css) css_seen=1 ;;
        esac
    done < <(printf '%s' "$html" | grep -oE '(src|href)="[^"]+\.(js|css)(\?[^" ]*)?"' | cut -d '"' -f 2 || true)

    [[ "$js_seen" -eq 1 ]] || { echo "ERROR: Frontend index does not reference a JavaScript asset: $root" >&2; return 1; }
    [[ "$css_seen" -eq 1 ]] || { echo "ERROR: Frontend index does not reference a CSS asset: $root" >&2; return 1; }
}

frontend_tree_checksum() {
    local root="$1"
    sudo bash -c 'set -Eeuo pipefail; cd "$1"; find . -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum' _ "$root" | cut -d ' ' -f 1
}

create_frontend_backup() {
    local source_checksum backup_checksum
    sudo test -d "$FRONTEND" || { echo "ERROR: Current frontend directory is missing." >&2; return 1; }
    verify_frontend_tree "$FRONTEND" || { echo "ERROR: Current frontend is incomplete; refusing to create a rollback backup." >&2; return 1; }
    sudo test ! -e "$FRONTEND_BACKUP" || { echo "ERROR: Frontend backup destination already exists; refusing to overwrite it: $FRONTEND_BACKUP" >&2; return 1; }
    sudo cp -a "$FRONTEND" "$FRONTEND_BACKUP" || { echo "ERROR: Could not copy the current frontend to its backup." >&2; return 1; }
    verify_frontend_tree "$FRONTEND_BACKUP" || { echo "ERROR: Previous frontend backup is incomplete or references missing assets." >&2; return 1; }
    sudo test -r "$FRONTEND_BACKUP/index.html" || { echo "ERROR: Privileged deployment process cannot read the frontend backup." >&2; return 1; }
    source_checksum="$(frontend_tree_checksum "$FRONTEND")" || { echo "ERROR: Could not checksum the current frontend." >&2; return 1; }
    backup_checksum="$(frontend_tree_checksum "$FRONTEND_BACKUP")" || { echo "ERROR: Could not checksum the frontend backup." >&2; return 1; }
    [[ -n "$source_checksum" && "$source_checksum" == "$backup_checksum" ]] || {
        echo "ERROR: Frontend backup checksum does not match the current frontend." >&2
        return 1
    }
    FRONTEND_BACKUP_CHECKSUM="$backup_checksum"
    FRONTEND_BACKUP_CREATED=1
    echo "Verified frontend backup: $FRONTEND_BACKUP (SHA-256 manifest $FRONTEND_BACKUP_CHECKSUM)."
}

wait_for_backend_ready() {
    local attempt service_state http_status="unavailable"
    for ((attempt = 1; attempt <= BACKEND_READY_ATTEMPTS; attempt++)); do
        service_state="$(sudo systemctl is-active "$SERVICE" 2>/dev/null || true)"
        if [[ "$service_state" == "active" ]]; then
            http_status="$(curl --silent --show-error --output /dev/null --write-out '%{http_code}' \
                --connect-timeout "$HEALTH_REQUEST_TIMEOUT" --max-time "$HEALTH_REQUEST_TIMEOUT" \
                "$HEALTH_URL" 2>/dev/null || true)"
            if [[ "$http_status" == "200" ]]; then
                echo "Backend is ready (HTTP 200; attempt $attempt/$BACKEND_READY_ATTEMPTS)."
                return 0
            fi
        fi
        if (( attempt < BACKEND_READY_ATTEMPTS )); then sleep "$BACKEND_READY_INTERVAL"; fi
    done

    service_state="$(sudo systemctl is-active "$SERVICE" 2>/dev/null || true)"
    echo "ERROR: Backend did not become ready after $BACKEND_READY_ATTEMPTS checks (service=$service_state, health HTTP=${http_status:-unavailable})." >&2
    sudo systemctl status "$SERVICE" --no-pager -l >&2 || true
    return 1
}

check_database_health() {
    local attempt http_status="unavailable"
    for ((attempt = 1; attempt <= DATABASE_READY_ATTEMPTS; attempt++)); do
        http_status="$(curl --silent --show-error --output /dev/null --write-out '%{http_code}' \
            --connect-timeout "$HEALTH_REQUEST_TIMEOUT" --max-time "$HEALTH_REQUEST_TIMEOUT" \
            "$DB_HEALTH_URL" 2>/dev/null || true)"
        if [[ "$http_status" == "200" ]]; then
            echo "Database health check passed (HTTP 200)."
            return 0
        fi
        if (( attempt < DATABASE_READY_ATTEMPTS )); then sleep "$BACKEND_READY_INTERVAL"; fi
    done
    echo "ERROR: Database health check failed after $DATABASE_READY_ATTEMPTS checks (HTTP=${http_status:-unavailable})." >&2
    return 1
}

verify_frontend_http() {
    local html asset asset_url code js_seen=0 css_seen=0
    html="$(curl --fail --silent --show-error --connect-timeout "$HEALTH_REQUEST_TIMEOUT" --max-time "$HEALTH_REQUEST_TIMEOUT" "$FRONTEND_URL/")" || return 1
    [[ -n "$html" ]] || { echo "ERROR: Frontend returned an empty index.html." >&2; return 1; }

    while IFS= read -r asset; do
        [[ -n "$asset" ]] || continue
        if [[ "$asset" == /* ]]; then
            asset_url="${FRONTEND_URL%/}$asset"
        else
            asset_url="${FRONTEND_URL%/}/$asset"
        fi
        code="$(curl --silent --show-error --output /dev/null --write-out '%{http_code}' --connect-timeout "$HEALTH_REQUEST_TIMEOUT" --max-time "$HEALTH_REQUEST_TIMEOUT" "$asset_url")" || return 1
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
    local original_status="$1" backup_checksum=""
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
            echo "Frontend rollback state: backup_created=$FRONTEND_BACKUP_CREATED, backup_path=${FRONTEND_BACKUP:-NOT SET}, publish_attempted=$FRONTEND_PUBLISH_ATTEMPTED."
            if [[ "$FRONTEND_BACKUP_CREATED" -eq 1 && -n "$FRONTEND_BACKUP" && -d "$FRONTEND_BACKUP" && -n "$FRONTEND_BACKUP_CHECKSUM" ]]; then
                if verify_frontend_tree "$FRONTEND_BACKUP"; then
                    backup_checksum="$(frontend_tree_checksum "$FRONTEND_BACKUP" 2>/dev/null || true)"
                else
                    backup_checksum=""
                fi
                if [[ -n "$backup_checksum" && "$backup_checksum" == "$FRONTEND_BACKUP_CHECKSUM" ]]; then
                    echo "Restoring verified previous frontend..."
                    if sudo rsync -a --delete "$FRONTEND_BACKUP/" "$FRONTEND/"; then
                        if set_frontend_permissions && verify_frontend_permissions && verify_frontend_http; then
                            echo "Previous frontend restored and verified."
                        else
                            echo "ERROR: Frontend files were restored but permission or HTTP verification failed."
                        fi
                    else
                        echo "ERROR: Frontend restoration failed."
                    fi
                else
                    echo "ERROR: Frontend backup checksum verification failed; it was not restored."
                fi
            else
                echo "ERROR: Frontend publication was attempted but this run has no complete, verified frontend backup (backup_created=$FRONTEND_BACKUP_CREATED, path_exists=$([[ -n "$FRONTEND_BACKUP" && -d "$FRONTEND_BACKUP" ]] && echo yes || echo no))."
            fi
        fi

        if [[ "$BACKEND_SWITCH_ATTEMPTED" -eq 1 && -n "$OLD" ]]; then
            echo "Restoring previous backend release..."
            if sudo ln -sfn "$OLD" "$CURRENT.rollback" && sudo mv -Tf "$CURRENT.rollback" "$CURRENT"; then
                if sudo systemctl restart "$SERVICE"; then
                    if wait_for_backend_ready && check_database_health; then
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
SCRIPT_PATH="$APP_DIR/scripts/deploy-uat.sh"
[[ -f "$SCRIPT_PATH" ]] || fail "Deployment script is missing from the repository."
SCRIPT_SHA256_AT_START="$(sha256sum "$SCRIPT_PATH" | cut -d ' ' -f 1)" || fail "Could not identify the running deployment script."
command -v git >/dev/null || fail "Git is not installed."
command -v sudo >/dev/null || fail "sudo is not installed."
command -v flock >/dev/null || fail "flock is required for deployment locking."

LOCK_DIR="$HOME/.cache/efm-fir"
install -d -m 0700 "$LOCK_DIR"
LOCK_FILE="$LOCK_DIR/deploy-uat.lock"
if [[ "${EFM_UAT_REEXEC_WITH_LOCK:-0}" == "1" ]]; then
    [[ -e "/proc/$$/fd/9" ]] || fail "The deployment lock was not preserved while reloading the updated script."
    [[ "$(readlink -f "/proc/$$/fd/9")" == "$(readlink -f "$LOCK_FILE")" ]] ||
        fail "The inherited deployment lock does not match this repository."
    flock -n 9 || fail "Could not retain the existing deployment lock while reloading the updated script."
else
    exec 9>"$LOCK_FILE"
    flock -n 9 || fail "Another UAT deployment is already running."
fi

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
UPDATED_SCRIPT_SHA256="$(sha256sum "$SCRIPT_PATH" | cut -d ' ' -f 1)" || fail "Could not verify the updated deployment script."
if [[ "$UPDATED_SCRIPT_SHA256" != "$SCRIPT_SHA256_AT_START" ]]; then
    if [[ "${EFM_UAT_SCRIPT_REEXECUTED:-0}" == "1" ]]; then
        fail "The deployment script changed again after its one allowed reload; refusing to continue."
    fi
    log "RELOAD UPDATED DEPLOYMENT SCRIPT"
    echo "The source update changed this script; restarting from the updated file before deployment."
    export EFM_UAT_SCRIPT_REEXECUTED=1
    export EFM_UAT_REEXEC_WITH_LOCK=1
    exec bash "$SCRIPT_PATH"
fi
COMMIT="$(git rev-parse HEAD)"
RELEASE_ID="$(date -u +%Y%m%d-%H%M%S)-$$"
RELEASE="$RELEASES_DIR/$RELEASE_ID"
log "DEPLOYMENT SOURCE"
git log -1 --oneline
echo "Commit: $COMMIT"
echo "Deployment script SHA-256: $UPDATED_SCRIPT_SHA256"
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
for cmd in npm node rsync curl awk grep cut find sed sort xargs sha256sum pg_dump pg_restore; do command -v "$cmd" >/dev/null || fail "Required command not found: $cmd"; done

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
wait_for_backend_ready || fail "Existing backend did not pass its bounded readiness check before activation."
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
create_frontend_backup || fail "Previous frontend could not be backed up and verified."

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

# ------------------------------------------------------------
# POST-ACTIVATION VALIDATION
# ------------------------------------------------------------
STAGE="POST-DEPLOYMENT HEALTH CHECKS"
log "VERIFY NGINX AND BACKEND"
sudo nginx -t
sudo systemctl is-active --quiet nginx || fail "Nginx is not active."
wait_for_backend_ready || fail "Backend did not become ready after activation."
check_database_health || fail "Database health endpoint did not become ready after activation."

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
