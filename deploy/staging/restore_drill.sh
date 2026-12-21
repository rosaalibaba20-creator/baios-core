#!/usr/bin/env bash
# Restore a backup into a SEPARATE drill database and verify health.
# Restoring over the live database is refused unless BOTH the explicit
# flag and the confirmation environment variable are provided.
# See docs/BACKUP_RESTORE_DRILL_FA.md.
set -eEuo pipefail
umask 077

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DOCKER_BIN="${DOCKER_BIN:-docker}"
COMPOSE_FILE="${BAIOS_COMPOSE_FILE:-$SCRIPT_DIR/compose.yml}"
ENV_FILE="${BAIOS_ENV_FILE:-$SCRIPT_DIR/.staging.env}"
DB_SERVICE="${BAIOS_DB_SERVICE:-db}"
LIVE_DB="${BAIOS_DB_NAME:-baios_staging}"
DB_USER="${BAIOS_DB_USER:-baios_staging}"
TARGET_DB=""
BACKUP_FILE=""
DRY_RUN=0
REPLACE_TARGET=0
DROP_AFTER=0
ALLOW_LIVE=0

usage() {
    cat <<'EOF'
Usage: restore_drill.sh [--target-db NAME] [--replace-target]
                         [--drop-target-after] [--dry-run] BACKUP.dump

Default target is a new, separate drill database
(baios_staging_restore_drill_<timestamp>); the live database is never
touched. Restoring over the live database additionally requires:
  --i-understand-this-overwrites-live-db
  BAIOS_RESTORE_CONFIRM=<live database name>
EOF
}

while [ $# -gt 0 ]; do
    case "$1" in
        --target-db) TARGET_DB="${2:-}"; shift ;;
        --replace-target) REPLACE_TARGET=1 ;;
        --drop-target-after) DROP_AFTER=1 ;;
        --dry-run) DRY_RUN=1 ;;
        --i-understand-this-overwrites-live-db) ALLOW_LIVE=1 ;;
        -h|--help) usage; exit 0 ;;
        -*) echo "FAIL: unknown argument: $1" >&2; usage >&2; exit 2 ;;
        *)
            if [ -n "$BACKUP_FILE" ]; then
                echo "FAIL: exactly one backup file is expected." >&2; exit 2
            fi
            BACKUP_FILE="$1" ;;
    esac
    shift
done

if [ -z "$BACKUP_FILE" ]; then
    echo "FAIL: no backup file given." >&2; usage >&2; exit 2
fi
if [ ! -f "$BACKUP_FILE" ] || [ ! -s "$BACKUP_FILE" ]; then
    echo "FAIL: backup file missing or empty: $BACKUP_FILE" >&2; exit 1
fi

if [ -z "$TARGET_DB" ]; then
    TARGET_DB="baios_staging_restore_drill_$(date -u +%Y%m%d%H%M%S)"
fi
if ! [[ "$TARGET_DB" =~ ^[a-z][a-z0-9_]*$ ]]; then
    echo "FAIL: target database name must match [a-z][a-z0-9_]*." >&2; exit 2
fi
if [ "${#TARGET_DB}" -gt 63 ]; then
    echo "FAIL: target database name is too long." >&2; exit 2
fi

IS_LIVE=0
if [ "$TARGET_DB" = "$LIVE_DB" ]; then
    IS_LIVE=1
    if [ "$ALLOW_LIVE" -ne 1 ] || [ "${BAIOS_RESTORE_CONFIRM:-}" != "$LIVE_DB" ]; then
        echo "FAIL: refusing to restore over live database '$LIVE_DB'." >&2
        echo "A live restore needs --i-understand-this-overwrites-live-db AND" >&2
        echo "BAIOS_RESTORE_CONFIRM=$LIVE_DB. For a drill, use a separate --target-db." >&2
        exit 1
    fi
fi

if [ "$DRY_RUN" -eq 1 ]; then
    echo "DRY-RUN: would restore $BACKUP_FILE into database '$TARGET_DB' (service '$DB_SERVICE')"
    if [ "$IS_LIVE" -eq 1 ]; then
        echo "DRY-RUN: WARNING target is the LIVE database."
    else
        echo "DRY-RUN: target is separate from live database '$LIVE_DB'."
    fi
    exit 0
fi

trap 'echo "FAIL: restore drill did not complete." >&2' ERR

if [ ! -f "$ENV_FILE" ]; then
    echo "FAIL: env file not found ($ENV_FILE). Run init_env.py first." >&2; exit 1
fi
if [ ! -f "$COMPOSE_FILE" ]; then
    echo "FAIL: compose file not found ($COMPOSE_FILE)." >&2; exit 1
fi

if [ -f "$BACKUP_FILE.sha256" ] && command -v sha256sum >/dev/null 2>&1; then
    if ! (cd "$(dirname "$BACKUP_FILE")" && sha256sum -c "$(basename "$BACKUP_FILE").sha256" >/dev/null); then
        echo "FAIL: checksum verification failed for $BACKUP_FILE" >&2; exit 1
    fi
    echo "Checksum verified."
fi

compose() {
    "$DOCKER_BIN" compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" "$@"
}

EXEC_ENV=()
if [ -n "${BAIOS_STAGING_DB_PASSWORD:-}" ]; then
    PGPASSWORD="$BAIOS_STAGING_DB_PASSWORD"
    export PGPASSWORD
    EXEC_ENV=(-e PGPASSWORD)
fi

psql_admin() {
    compose exec -T "${EXEC_ENV[@]}" "$DB_SERVICE" \
        psql --no-password --username "$DB_USER" --dbname postgres \
        -v ON_ERROR_STOP=1 "$@"
}
psql_target() {
    compose exec -T "${EXEC_ENV[@]}" "$DB_SERVICE" \
        psql --no-password --username "$DB_USER" --dbname "$TARGET_DB" \
        -v ON_ERROR_STOP=1 "$@"
}

START_EPOCH="$(date +%s)"
echo "Restore drill started: $(date -u +%Y-%m-%dT%H:%M:%SZ) target='$TARGET_DB'"

compose up -d "$DB_SERVICE" >/dev/null

EXISTS="$(psql_admin -At -c "SELECT 1 FROM pg_database WHERE datname = '$TARGET_DB'")"
if [ "$IS_LIVE" -eq 0 ]; then
    if [ "$EXISTS" = "1" ]; then
        if [ "$REPLACE_TARGET" -ne 1 ]; then
            echo "FAIL: target database '$TARGET_DB' already exists; pick another name or pass --replace-target." >&2
            exit 1
        fi
        psql_admin -c "DROP DATABASE \"$TARGET_DB\" WITH (FORCE)" >/dev/null
    fi
    psql_admin -c "CREATE DATABASE \"$TARGET_DB\" TEMPLATE template0" >/dev/null
fi

RESTORE_FLAGS=(--exit-on-error --single-transaction --no-owner --no-privileges)
if [ "$IS_LIVE" -eq 1 ]; then
    RESTORE_FLAGS+=(--clean --if-exists)
fi
compose exec -T "${EXEC_ENV[@]}" "$DB_SERVICE" \
    pg_restore --no-password --username "$DB_USER" --dbname "$TARGET_DB" \
    "${RESTORE_FLAGS[@]}" < "$BACKUP_FILE"

echo "Health checks on '$TARGET_DB':"
for table in baios_club_members baios_club_activities \
             baios_club_consent_evidence baios_outbox baios_access_audit; do
    count="$(psql_target -At -c "SELECT count(*) FROM $table")"
    echo "  $table = $count"
done
MIGRATION="$(psql_target -At -c "SELECT COALESCE(max(version), 0) FROM baios_schema_migrations")"
echo "  baios_schema_migrations max(version) = $MIGRATION"

ELAPSED=$(( $(date +%s) - START_EPOCH ))
echo "Observed restore time: ${ELAPSED}s (record this against the owner-approved RTO target; this script sets no target)."

if [ "$DROP_AFTER" -eq 1 ] && [ "$IS_LIVE" -eq 0 ]; then
    psql_admin -c "DROP DATABASE \"$TARGET_DB\" WITH (FORCE)" >/dev/null
    echo "Drill database '$TARGET_DB' dropped."
elif [ "$IS_LIVE" -eq 0 ]; then
    echo "Drill database '$TARGET_DB' kept for inspection; drop it when done."
fi

echo "SUCCESS: restore drill completed into '$TARGET_DB' in ${ELAPSED}s."
