#!/usr/bin/env bash
# Logical backup of the staging PostgreSQL database via the running
# compose "db" service. Never prints secrets; the dump is written with
# owner-only permissions. See docs/BACKUP_RESTORE_DRILL_FA.md.
set -eEuo pipefail
umask 077
unset CDPATH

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

validate_limit() {
    if ! [[ "$2" =~ ^[0-9]{1,19}$ ]] || ! [ "$2" -gt 0 ] 2>/dev/null; then
        echo "FAIL: $1 must be a positive integer (up to 19 digits, signed 64-bit)." >&2
        exit 2
    fi
}
validate_limit BAIOS_BACKUP_KEEP "$KEEP"
validate_limit BAIOS_BACKUP_MAX_AGE_DAYS "$MAX_AGE_DAYS"
if [[ "$DB_NAME" == */* ]]; then
    echo "FAIL: BAIOS_DB_NAME cannot contain a path separator." >&2
    exit 2
fi

TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
FINAL="$BACKUP_DIR/${DB_NAME}-${TIMESTAMP}.dump"

if [ "$DRY_RUN" -eq 1 ]; then
    echo "DRY-RUN: would pg_dump database '$DB_NAME' (service '$DB_SERVICE') to $FINAL"
    echo "DRY-RUN: would retain the newest $KEEP dump(s) up to $MAX_AGE_DAYS day(s) old in $BACKUP_DIR"
    exit 0
fi

WORK_DIR=""
BASE="${FINAL##*/}"
cleanup() {
    if [ -n "$WORK_DIR" ]; then
        rm -f -- "$WORK_DIR/$BASE" "$WORK_DIR/$BASE.sha256"
        rmdir -- "$WORK_DIR"
    fi
}
trap cleanup EXIT
trap 'echo "FAIL: backup did not complete; check the backup directory." >&2' ERR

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

# Serialize publication and rotation in the same directory. The kernel
# releases the lock even if a writer is interrupted.
exec 9< "$BACKUP_DIR"
if ! flock -n 9; then
    echo "FAIL: cannot lock backup directory for this run." >&2
    exit 1
fi
for dest in "$FINAL" "$FINAL.sha256"; do
    if [ -e "$dest" ] || [ -L "$dest" ]; then
        echo "FAIL: backup path already exists: $dest" >&2
        exit 1
    fi
done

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

WORK_DIR="$(mktemp -d -- "$BACKUP_DIR/.backup.XXXXXXXX")"
PARTIAL="$WORK_DIR/$BASE"
echo "Backing up database '$DB_NAME' from service '$DB_SERVICE' ..."
compose exec -T "${EXEC_ENV[@]}" "$DB_SERVICE" \
    pg_dump --no-password --username "$DB_USER" --dbname "$DB_NAME" \
    --format=custom --no-owner --no-privileges > "$PARTIAL"

if [ ! -s "$PARTIAL" ]; then
    echo "FAIL: pg_dump produced an empty file." >&2
    exit 1
fi
chmod 600 "$PARTIAL"
# Finish both files privately. Publish the dump last so a reader never
# discovers the new snapshot before its checksum is ready.
(cd -P -- "$WORK_DIR" && sha256sum -- "$BASE") > "$PARTIAL.sha256"
chmod 600 "$PARTIAL.sha256"
# A different writer may not honor flock. Link each private file without
# replacing a name created after preflight. The EXIT trap removes private links.
ln -T -- "$PARTIAL.sha256" "$FINAL.sha256"
if ! ln -T -- "$PARTIAL" "$FINAL"; then
    if [ "$FINAL.sha256" -ef "$PARTIAL.sha256" ]; then
        rm -f -- "$FINAL.sha256"
    fi
    echo "FAIL: could not publish backup without replacing an existing file." >&2
    exit 1
fi

# Reserve one slot for the new backup. Only older, valid UTC names
# belonging to this database participate in rotation.
python3 - "$BACKUP_DIR" "$DB_NAME" "$TIMESTAMP" "$KEEP" "$MAX_AGE_DAYS" <<'PYTHON'
import sys
from datetime import datetime
from pathlib import Path

directory, database, stamp, keep, days = sys.argv[1:]
pattern = "%Y%m%dT%H%M%SZ"
current = datetime.strptime(stamp, pattern)
max_age = int(days) * 86400
prefix = database + "-"
count = 1
for path in sorted(Path(directory).iterdir(), reverse=True):
    if not path.name.startswith(prefix) or not path.name.endswith(".dump"):
        continue
    candidate = path.name[len(prefix):-len(".dump")]
    if len(candidate) != len(stamp) or candidate >= stamp or path.is_symlink() or not path.is_file():
        continue
    try:
        created = datetime.strptime(candidate, pattern)
    except ValueError:
        continue
    if created.strftime(pattern) != candidate:
        continue
    count += 1
    expired = (current - created).total_seconds() > max_age
    if expired or count > int(keep):
        path.unlink()
        Path(f"{path}.sha256").unlink(missing_ok=True)
        reason = f"Expired (>{days}d)" if expired else "Rotated out"
        print(f"{reason}: {path.name}")
PYTHON

SIZE="$(wc -c < "$FINAL" | tr -d ' ')"
echo "SUCCESS: backup written to $FINAL ($SIZE bytes); retaining newest $KEEP dump(s) up to $MAX_AGE_DAYS day(s) old."
