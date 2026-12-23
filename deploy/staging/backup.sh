#!/usr/bin/env bash
# Logical backup of the staging PostgreSQL database via the running
# compose "db" service. Never prints secrets; the dump is written with
# owner-only permissions. See docs/BACKUP_RESTORE_DRILL_FA.md.
set -eEuo pipefail
umask 077

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DOCKER_BIN="${DOCKER_BIN:-docker}"
COMPOSE_FILE="${BAIOS_COMPOSE_FILE:-$SCRIPT_DIR/compose.yml}"
ENV_FILE="${BAIOS_ENV_FILE:-$SCRIPT_DIR/.staging.env}"
DB_SERVICE="${BAIOS_DB_SERVICE:-db}"
DB_NAME="${BAIOS_DB_NAME:-baios_staging}"
DB_USER="${BAIOS_DB_USER:-baios_staging}"
BACKUP_DIR="${BAIOS_BACKUP_DIR:-$HOME/baios-staging-backups}"
KEEP="${BAIOS_BACKUP_KEEP:-14}"
MAX_AGE_DAYS="${BAIOS_BACKUP_MAX_AGE_DAYS:-30}"
DRY_RUN=0

usage() {
    cat <<'EOF'
Usage: backup.sh [--dry-run]

Environment (names only; values stay on the host):
  BAIOS_BACKUP_DIR          destination directory (default: ~/baios-staging-backups)
  BAIOS_BACKUP_KEEP         number of newest dumps to retain (default: 14)
  BAIOS_BACKUP_MAX_AGE_DAYS max dump age in days before purge (default: 30)
  BAIOS_COMPOSE_FILE        compose file (default: compose.yml next to this script)
  BAIOS_ENV_FILE            compose env file (default: .staging.env next to this script)
  BAIOS_DB_SERVICE          compose service name (default: db)
  BAIOS_DB_NAME             database name (default: baios_staging)
  BAIOS_DB_USER             database user (default: baios_staging)
EOF
}

while [ $# -gt 0 ]; do
    case "$1" in
        --dry-run) DRY_RUN=1 ;;
        -h|--help) usage; exit 0 ;;
        *) echo "FAIL: unknown argument: $1" >&2; usage >&2; exit 2 ;;
    esac
    shift
done

case "$KEEP" in
    ''|*[!0-9]*|0) echo "FAIL: BAIOS_BACKUP_KEEP must be a positive integer." >&2; exit 2 ;;
esac
case "$MAX_AGE_DAYS" in
    ''|*[!0-9]*|0) echo "FAIL: BAIOS_BACKUP_MAX_AGE_DAYS must be a positive integer." >&2; exit 2 ;;
esac

TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
FINAL="$BACKUP_DIR/${DB_NAME}-${TIMESTAMP}.dump"

if [ "$DRY_RUN" -eq 1 ]; then
    echo "DRY-RUN: would pg_dump database '$DB_NAME' (service '$DB_SERVICE') to $FINAL"
    echo "DRY-RUN: would retain the newest $KEEP dump(s) up to $MAX_AGE_DAYS day(s) old in $BACKUP_DIR"
    exit 0
fi

PARTIAL=""
cleanup() {
    if [ -n "$PARTIAL" ] && [ -e "$PARTIAL" ]; then
        rm -f "$PARTIAL"
    fi
}
trap cleanup EXIT
trap 'echo "FAIL: backup did not complete; no new dump was kept." >&2' ERR

if [ ! -f "$ENV_FILE" ]; then
    echo "FAIL: env file not found ($ENV_FILE). Run init_env.py first." >&2
    exit 1
fi
if [ ! -f "$COMPOSE_FILE" ]; then
    echo "FAIL: compose file not found ($COMPOSE_FILE)." >&2
    exit 1
fi

mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR" 2>/dev/null || true

compose() {
    "$DOCKER_BIN" compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" "$@"
}

RUNNING="$(compose ps --status running -q "$DB_SERVICE" || true)"
if [ -z "$RUNNING" ]; then
    echo "FAIL: compose service '$DB_SERVICE' is not running; start the stack first." >&2
    exit 1
fi

# Pass the password through by name only (never in argv, never printed)
# when the operator exported it; otherwise rely on the container's local
# socket authentication, as the compose healthcheck already does.
EXEC_ENV=()
if [ -n "${BAIOS_STAGING_DB_PASSWORD:-}" ]; then
    PGPASSWORD="$BAIOS_STAGING_DB_PASSWORD"
    export PGPASSWORD
    EXEC_ENV=(-e PGPASSWORD)
fi

PARTIAL="$FINAL.partial"
echo "Backing up database '$DB_NAME' from service '$DB_SERVICE' ..."
compose exec -T "${EXEC_ENV[@]}" "$DB_SERVICE" \
    pg_dump --no-password --username "$DB_USER" --dbname "$DB_NAME" \
    --format=custom --no-owner --no-privileges > "$PARTIAL"

if [ ! -s "$PARTIAL" ]; then
    echo "FAIL: pg_dump produced an empty file." >&2
    exit 1
fi
chmod 600 "$PARTIAL"
mv "$PARTIAL" "$FINAL"
PARTIAL=""

if command -v sha256sum >/dev/null 2>&1; then
    (cd "$BACKUP_DIR" && sha256sum "$(basename "$FINAL")") > "$FINAL.sha256"
    chmod 600 "$FINAL.sha256"
fi

# Rotation: keep the newest $KEEP dumps and purge any dump older than $MAX_AGE_DAYS days.
CUTOFF_STAMP="$(date -u -d "${MAX_AGE_DAYS} days ago" +%Y%m%dT%H%M%SZ 2>/dev/null || python3 -c "import datetime; print((datetime.datetime.now(datetime.timezone.utc)-datetime.timedelta(days=${MAX_AGE_DAYS})).strftime('%Y%m%dT%H%M%SZ'))")"
COUNT=0
PREFIX="${DB_NAME}-"
while IFS= read -r old; do
    [ -n "$old" ] || continue
    BASE="$(basename "$old")"
    STAMP="${BASE#"$PREFIX"}"
    STAMP="${STAMP%.dump}"
    COUNT=$((COUNT + 1))
    EXPIRED=0
    if [ "$old" != "$FINAL" ] && [[ "$STAMP" =~ ^[0-9]{8}T[0-9]{6}Z$ ]] && [ "$STAMP" \< "$CUTOFF_STAMP" ]; then
        EXPIRED=1
    fi
    if [ "$COUNT" -gt "$KEEP" ] || [ "$EXPIRED" -eq 1 ]; then
        rm -f "$old" "$old.sha256"
        if [ "$EXPIRED" -eq 1 ]; then
            echo "Expired (>${MAX_AGE_DAYS}d): $BASE"
        else
            echo "Rotated out: $BASE"
        fi
    fi
done <<EOF
$(find "$BACKUP_DIR" -maxdepth 1 -type f -name "${DB_NAME}-*.dump" | sort -r)
EOF

SIZE="$(wc -c < "$FINAL" | tr -d ' ')"
echo "SUCCESS: backup written to $FINAL ($SIZE bytes); retaining newest $KEEP dump(s) up to $MAX_AGE_DAYS day(s) old."
