#!/usr/bin/env bash
# Restore a backup into a SEPARATE drill database and verify health.
# Restoring over the live database is refused unless BOTH the explicit
# flag and the confirmation environment variable are provided.
# See docs/BACKUP_RESTORE_DRILL_FA.md.
set -eEuo pipefail
umask 077
unset CDPATH

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DOCKER_BIN="${DOCKER_BIN:-docker}"
COMPOSE_FILE="${BAIOS_COMPOSE_FILE:-$SCRIPT_DIR/compose.yml}"
ENV_FILE="${BAIOS_ENV_FILE:-$SCRIPT_DIR/.staging.env}"
DB_SERVICE="${BAIOS_DB_SERVICE:-db}"
LIVE_DB="${BAIOS_DB_NAME:-baios_staging}"
DB_USER="${BAIOS_DB_USER:-baios_staging}"
DEFAULT_RTO=14400
DEFAULT_RPO=86400
RTO_TARGET_SECONDS="${BAIOS_RTO_TARGET_SECONDS:-$DEFAULT_RTO}"
RPO_TARGET_SECONDS="${BAIOS_RPO_TARGET_SECONDS:-$DEFAULT_RPO}"
TARGET_DB=""
BACKUP_FILE=""
DRY_RUN=0
REPLACE_TARGET=0
DROP_AFTER=0
ALLOW_LIVE=0
REQUIRE_CHECKSUM=0
REQUIRE_TENANT_CLUB=0
ENFORCE_RTO=0
ENFORCE_RPO=0
RTO_LABEL=owner-approved
RPO_LABEL=owner-approved
if [ "$RTO_TARGET_SECONDS" != "$DEFAULT_RTO" ]; then RTO_LABEL=configured; fi
if [ "$RPO_TARGET_SECONDS" != "$DEFAULT_RPO" ]; then RPO_LABEL=configured; fi

usage() {
    cat <<'EOF'
Usage: restore_drill.sh [--target-db NAME] [--replace-target]
                         [--drop-target-after] [--require-checksum]
                         [--require-tenant-club] [--enforce-rto] [--enforce-rpo]
                         [--dry-run] BACKUP.dump

--enforce-rpo rejects missing, invalid, future or stale UTC filename
timestamps before contacting Compose, including in dry-run mode.
It checks backup age, not the contents or origin of the snapshot.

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
        --require-checksum) REQUIRE_CHECKSUM=1 ;;
        --require-tenant-club) REQUIRE_TENANT_CLUB=1 ;;
        --enforce-rto) ENFORCE_RTO=1 ;;
        --enforce-rpo) ENFORCE_RPO=1 ;;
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

validate_seconds() {
    if ! [[ "$2" =~ ^[0-9]+$ ]] || ! [ "$2" -gt 0 ] 2>/dev/null; then
        echo "FAIL: $1 must be a positive integer." >&2; exit 2
    fi
}
validate_seconds BAIOS_RTO_TARGET_SECONDS "$RTO_TARGET_SECONDS"
validate_seconds BAIOS_RPO_TARGET_SECONDS "$RPO_TARGET_SECONDS"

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

# UTC is for the age of the snapshot. Measure the duration separately so
# a wall-clock correction cannot make a slow restore look successful.
monotonic_ns() {
    python3 -c 'import time; print(time.monotonic_ns())'
}
START_NS="$(monotonic_ns)"
START_EPOCH="$(date +%s)"
BACKUP_BASE="${BACKUP_FILE##*/}"
RPO_STATUS=UNKNOWN
if [[ "$BACKUP_BASE" =~ -([0-9]{4})([0-9]{2})([0-9]{2})T([0-9]{2})([0-9]{2})([0-9]{2})Z\.dump$ ]]; then
    BACKUP_ISO="${BASH_REMATCH[1]}-${BASH_REMATCH[2]}-${BASH_REMATCH[3]}T${BASH_REMATCH[4]}:${BASH_REMATCH[5]}:${BASH_REMATCH[6]}Z"
    if BACKUP_EPOCH="$(date -u -d "$BACKUP_ISO" +%s 2>/dev/null)" && [ "$BACKUP_EPOCH" -le "$START_EPOCH" ]; then
        BACKUP_AGE=$(( START_EPOCH - BACKUP_EPOCH ))
        echo "Backup age: ${BACKUP_AGE}s ($RPO_LABEL RPO target: ${RPO_TARGET_SECONDS}s)."
        if [ "$BACKUP_AGE" -le "$RPO_TARGET_SECONDS" ]; then
            RPO_STATUS=WITHIN_TARGET
        else
            RPO_STATUS=EXCEEDED
        fi
    fi
fi
echo "RPO estimate based on UTC filename at drill start."
echo "RPO status: $RPO_STATUS"
if [ "$RPO_STATUS" = UNKNOWN ]; then
    echo "WARNING: missing, invalid or future backup timestamp." >&2
fi
if [ "$ENFORCE_RPO" -eq 1 ] && [ "$RPO_STATUS" != WITHIN_TARGET ]; then
    echo "FAIL: cannot confirm backup age within RPO target ${RPO_TARGET_SECONDS}s." >&2
    exit 1
fi

# On Linux, opening /dev/fd/8 again gives sha256sum its own offset on
# the pinned file. Preserve GNU sha256sum escaping for unusual file names.
checksum_record() {
    local result name="$BACKUP_BASE" prefix=""
    result="$(sha256sum -- /dev/fd/8)" || return 1
    name=${name//\\/\\\\}
    name=${name//$'\n'/\\n}
    name=${name//$'\r'/\\r}
    if [ "$name" != "$BACKUP_BASE" ]; then prefix='\'; fi
    printf '%s%s  %s\n' "$prefix" "${result%% *}" "$name"
}

# Only compare the exact, single-file record produced by backup.sh.
# Never let a sidecar select a different dump for verification.
verify_checksum() {
    if [ -f "$BACKUP_FILE.sha256" ]; then
        if ! command -v sha256sum >/dev/null 2>&1; then
            if [ "$REQUIRE_CHECKSUM" -eq 1 ]; then
                echo "FAIL: sha256sum is required to verify $BACKUP_FILE.sha256" >&2; exit 1
            fi
            echo "WARNING: sha256sum unavailable; checksum sidecar not verified." >&2
        elif ! checksum_record | cmp -s - "$BACKUP_FILE.sha256"; then
            echo "FAIL: checksum verification failed for $BACKUP_FILE" >&2; exit 1
        else
            echo "Checksum verified."
        fi
    elif [ "$REQUIRE_CHECKSUM" -eq 1 ]; then
        echo "FAIL: checksum sidecar missing: $BACKUP_FILE.sha256" >&2; exit 1
    else
        echo "WARNING: checksum sidecar missing ($BACKUP_FILE.sha256); integrity not verified." >&2
    fi
}

if [ "$DRY_RUN" -eq 0 ] || [ "$REQUIRE_CHECKSUM" -eq 1 ]; then
    # Keep the selected inode open across Compose startup and target setup.
    # Rotation may unlink its name after this check without interrupting us.
    exec 8< "$BACKUP_FILE"
    verify_checksum
    if ! [ "$BACKUP_FILE" -ef /dev/fd/8 ]; then
        echo "FAIL: backup changed during verification." >&2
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

echo "Restore drill started: $(date -u -d "@$START_EPOCH" +%Y-%m-%dT%H:%M:%SZ) target='$TARGET_DB'"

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
    "${RESTORE_FLAGS[@]}" <&8
exec 8<&-

echo "Health checks on '$TARGET_DB':"
for table in baios_club_members baios_club_activities \
             baios_club_consent_evidence baios_outbox baios_access_audit; do
    count="$(psql_target -At -c "SELECT count(*) FROM $table")"
    echo "  $table = $count"
done
MIGRATION="$(psql_target -At -c "SELECT COALESCE(max(version), 0) FROM baios_schema_migrations")"
echo "  baios_schema_migrations max(version) = $MIGRATION"

echo "Scoped tenant-club health checks on '$TARGET_DB':"
MISSING_SCOPED=()
for table in baios_tenant_club_members baios_tenant_club_activities \
             baios_tenant_club_consent baios_tenant_club_deletion_requests \
             baios_tenant_resources baios_tenant_outbox baios_tenant_audit; do
    present="$(psql_target -At -c "SELECT CASE WHEN to_regclass(format('%I.%I', current_schema(), '$table')) IS NULL THEN 0 ELSE 1 END")"
    if [ "$present" = "1" ]; then
        count="$(psql_target -At -c "SELECT count(*) FROM $table")"
        echo "  $table = $count"
    else
        echo "  $table = (absent)"
        MISSING_SCOPED+=("$table")
    fi
done

# A pre-retention database can have every table and still be unable
# to record anonymization or completion. Resolve columns without reading rows.
RETENTION_READY=1
if [ "$REQUIRE_TENANT_CLUB" -eq 1 ] && [ "${#MISSING_SCOPED[@]}" -eq 0 ]; then
    if ! nullable_fields="$(psql_target -At -c "
        SELECT m.tenant_id, m.member_id, m.mobile, m.first_name, m.anonymized_at,
               d.tenant_id, d.operation_id, d.member_id, d.actor_id, d.request_id,
               d.status, d.recorded_at, d.completed_at, d.completed_by,
               c.tenant_id, c.operation_id, c.member_id, c.actor_id, c.request_id,
               c.purpose, c.policy_version, c.decision, c.sequence, c.recorded_at,
               a.tenant_id, a.request_id, a.actor_id, a.action, a.recorded_at
          FROM baios_tenant_club_members m
          CROSS JOIN baios_tenant_club_deletion_requests d
          CROSS JOIN baios_tenant_club_consent c
          CROSS JOIN baios_tenant_audit a
         LIMIT 0;
        SELECT count(*) FROM pg_catalog.pg_attribute
         WHERE attrelid = 'baios_tenant_club_members'::regclass
           AND attname IN ('mobile', 'first_name')
           AND NOT attisdropped AND NOT attnotnull")" || [ "$nullable_fields" != 2 ]; then
        RETENTION_READY=0
    fi
fi

END_NS="$(monotonic_ns)"
# Round up for display and comparison. Never hide a sub-second overrun
# and never multiply the operator's threshold into an overflowing integer.
ELAPSED_MS=$(( (END_NS - START_NS + 999999) / 1000000 ))
printf -v ELAPSED '%d.%03d' "$(( ELAPSED_MS / 1000 ))" "$(( ELAPSED_MS % 1000 ))"
echo "Observed restore time: ${ELAPSED}s ($RTO_LABEL RTO target: ${RTO_TARGET_SECONDS}s)."
RTO_EXCEEDED=0
if [ "$(( (ELAPSED_MS + 999) / 1000 ))" -le "$RTO_TARGET_SECONDS" ]; then
    echo "RTO status: WITHIN_TARGET"
else
    RTO_EXCEEDED=1
    echo "RTO status: EXCEEDED"
fi

if [ "$DROP_AFTER" -eq 1 ] && [ "$IS_LIVE" -eq 0 ]; then
    psql_admin -c "DROP DATABASE \"$TARGET_DB\" WITH (FORCE)" >/dev/null
    echo "Drill database '$TARGET_DB' dropped."
elif [ "$IS_LIVE" -eq 0 ]; then
    echo "Drill database '$TARGET_DB' kept for inspection; drop it when done."
fi

if [ "$REQUIRE_TENANT_CLUB" -eq 1 ] && [ "${#MISSING_SCOPED[@]}" -gt 0 ]; then
    echo "FAIL: missing required scoped tenant-club table(s): ${MISSING_SCOPED[*]}" >&2
    exit 1
fi
if [ "$RETENTION_READY" -ne 1 ]; then
    echo "FAIL: cannot verify required tenant-club retention columns." >&2
    exit 1
fi
if [ "$ENFORCE_RTO" -eq 1 ] && [ "$RTO_EXCEEDED" -eq 1 ]; then
    echo "FAIL: restore time ${ELAPSED}s exceeded RTO target ${RTO_TARGET_SECONDS}s." >&2
    exit 1
fi

echo "SUCCESS: restore drill completed into '$TARGET_DB' in ${ELAPSED}s."
