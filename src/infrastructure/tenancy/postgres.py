"""Opt-in PostgreSQL foundation for scoped Sandbox persistence."""

from datetime import datetime, timedelta, timezone
from uuid import UUID

from psycopg import sql
from psycopg.types.json import Jsonb

from shared.tenant_context import TenantContext
from shared.tenant_resource_scope import TenantResourceKey

TENANT_AUDIT_RETENTION_DAYS = 365
_ZERO_UUID = UUID(int=0)

_TABLES = ("baios_tenant_resources", "baios_tenant_outbox", "baios_tenant_audit")
_SCHEMA = (
    """
    CREATE TABLE baios_tenant_resources (
        tenant_id uuid NOT NULL CHECK (tenant_id <> '00000000-0000-0000-0000-000000000000'),
        resource_id uuid NOT NULL CHECK (resource_id <> '00000000-0000-0000-0000-000000000000'),
        payload jsonb NOT NULL,
        PRIMARY KEY (tenant_id, resource_id)
    )
    """,
    """
    CREATE TABLE baios_tenant_outbox (
        tenant_id uuid NOT NULL,
        message_id uuid NOT NULL CHECK (message_id <> '00000000-0000-0000-0000-000000000000'),
        resource_id uuid NOT NULL,
        event_type text NOT NULL,
        PRIMARY KEY (tenant_id, message_id),
        FOREIGN KEY (tenant_id, resource_id) REFERENCES baios_tenant_resources (tenant_id, resource_id)
    )
    """,
    """
    CREATE TABLE baios_tenant_audit (
        tenant_id uuid NOT NULL CHECK (tenant_id <> '00000000-0000-0000-0000-000000000000'),
        request_id uuid NOT NULL CHECK (request_id <> '00000000-0000-0000-0000-000000000000'),
        actor_id uuid NOT NULL CHECK (actor_id <> '00000000-0000-0000-0000-000000000000'),
        action text NOT NULL,
        recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        PRIMARY KEY (tenant_id, request_id)
    )
    """,
)


def _require_transaction(session):
    if not session.is_active():
        raise RuntimeError("Tenant schema changes require an active transaction")


def tenant_audit_cutoff(
    *, retention_days: int = TENANT_AUDIT_RETENTION_DAYS, now: datetime | None = None
) -> datetime:
    if isinstance(retention_days, bool) or not isinstance(retention_days, int) or retention_days <= 0:
        raise ValueError("retention_days must be a positive integer")
    current = datetime.now(timezone.utc) if now is None else now
    if current.tzinfo is None or current.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    return current.astimezone(timezone.utc) - timedelta(days=retention_days)


def create_tenant_schema(session):
    _require_transaction(session)
    with session.cursor() as cursor:
        for statement in _SCHEMA:
            cursor.execute(statement)


def upgrade_tenant_schema(session):
    """Idempotently add retention timestamp to an existing baios_tenant_audit table."""
    _require_transaction(session)
    with session.cursor() as cursor:
        cursor.execute(
            "ALTER TABLE baios_tenant_audit "
            "ADD COLUMN IF NOT EXISTS recorded_at timestamptz NOT NULL DEFAULT clock_timestamp()"
        )


def purge_expired_tenant_audit(
    session,
    *,
    retention_days: int = TENANT_AUDIT_RETENTION_DAYS,
    now: datetime | None = None,
    apply: bool = False,
    tenant_id: UUID | None = None,
) -> dict:
    """Count or delete baios_tenant_audit rows older than the retention window (dry-run by default)."""
    cutoff = tenant_audit_cutoff(retention_days=retention_days, now=now)
    if tenant_id is not None:
        if not isinstance(tenant_id, UUID) or tenant_id == _ZERO_UUID:
            raise ValueError("tenant_id must be a non-zero UUID")
    if apply:
        _require_transaction(session)
    with session.cursor() as cursor:
        if tenant_id is None:
            cursor.execute(
                "SELECT count(*) AS total FROM baios_tenant_audit WHERE recorded_at < %s",
                (cutoff,),
            )
            eligible = cursor.fetchone()["total"]
            deleted = 0
            if apply and eligible > 0:
                cursor.execute(
                    "DELETE FROM baios_tenant_audit WHERE recorded_at < %s",
                    (cutoff,),
                )
                deleted = cursor.rowcount
        else:
            cursor.execute(
                "SELECT count(*) AS total FROM baios_tenant_audit "
                "WHERE tenant_id = %s AND recorded_at < %s",
                (tenant_id, cutoff),
            )
            eligible = cursor.fetchone()["total"]
            deleted = 0
            if apply and eligible > 0:
                cursor.execute(
                    "DELETE FROM baios_tenant_audit WHERE tenant_id = %s AND recorded_at < %s",
                    (tenant_id, cutoff),
                )
                deleted = cursor.rowcount
    return {
        "table": "baios_tenant_audit",
        "retention_days": retention_days,
        "cutoff": cutoff.isoformat(),
        "tenant_id": str(tenant_id) if tenant_id is not None else None,
        "eligible": eligible,
        "deleted": deleted,
        "applied": bool(apply),
    }


def rollback_empty_tenant_schema(session):
    """Reverse the opt-in migration only while every scoped table is empty."""
    _require_transaction(session)
    names = [sql.Identifier(name) for name in _TABLES]
    with session.cursor() as cursor:
        cursor.execute(sql.SQL("LOCK TABLE {} IN ACCESS EXCLUSIVE MODE").format(sql.SQL(", ").join(names)))
        for name in names:
            cursor.execute(sql.SQL("SELECT 1 FROM {} LIMIT 1").format(name))
            if cursor.fetchone() is not None:
                raise RuntimeError("Refusing to roll back a nonempty tenant schema")
        for name in reversed(names):
            cursor.execute(sql.SQL("DROP TABLE {}").format(name))


class PostgresTenantRepository:
    def __init__(self, session, context: TenantContext):
        if not isinstance(context, TenantContext):
            raise PermissionError("Tenant access denied")
        self._session = session
        self._context = context

    def insert_resource(self, key: TenantResourceKey, payload: dict):
        self._context.require_tenant(key.tenant_id)
        with self._session.cursor() as cursor:
            cursor.execute(
                "INSERT INTO baios_tenant_resources (tenant_id, resource_id, payload) VALUES (%s, %s, %s)",
                (self._context.tenant_id, key.resource_id, Jsonb(payload)),
            )

    def update_resource(self, key: TenantResourceKey, payload: dict) -> bool:
        self._context.require_tenant(key.tenant_id)
        with self._session.cursor() as cursor:
            cursor.execute(
                "UPDATE baios_tenant_resources SET payload = %s WHERE tenant_id = %s AND resource_id = %s",
                (Jsonb(payload), self._context.tenant_id, key.resource_id),
            )
            return cursor.rowcount == 1

    def get_resource(self, key: TenantResourceKey) -> dict | None:
        self._context.require_tenant(key.tenant_id)
        with self._session.cursor() as cursor:
            cursor.execute(
                "SELECT payload FROM baios_tenant_resources WHERE tenant_id = %s AND resource_id = %s",
                (self._context.tenant_id, key.resource_id),
            )
            row = cursor.fetchone()
            return row["payload"] if row is not None else None

    def add_outbox_event(self, key: TenantResourceKey, message_id: UUID, event_type: str):
        self._context.require_tenant(key.tenant_id)
        with self._session.cursor() as cursor:
            cursor.execute(
                """INSERT INTO baios_tenant_outbox (tenant_id, message_id, resource_id, event_type)
                    VALUES (%s, %s, %s, %s)""",
                (self._context.tenant_id, message_id, key.resource_id, event_type),
            )

    def add_event_envelope(self, key, message_id, event_type, request_id, payload, created_at):
        self._context.require_tenant(key.tenant_id)
        with self._session.cursor() as cursor:
            cursor.execute(
                """INSERT INTO baios_tenant_outbox
                       (tenant_id, message_id, resource_id, event_type, request_id, payload, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                (self._context.tenant_id, message_id, key.resource_id, event_type, request_id, Jsonb(payload), created_at),
            )

    def get_outbox_event(self, message_id: UUID) -> dict | None:
        with self._session.cursor() as cursor:
            cursor.execute(
                "SELECT resource_id, event_type FROM baios_tenant_outbox WHERE tenant_id = %s AND message_id = %s",
                (self._context.tenant_id, message_id),
            )
            return cursor.fetchone()

    def record_audit(self, request_id: UUID, action: str):
        with self._session.cursor() as cursor:
            cursor.execute(
                "INSERT INTO baios_tenant_audit (tenant_id, request_id, actor_id, action) VALUES (%s, %s, %s, %s)",
                (self._context.tenant_id, request_id, self._context.actor_id, action),
            )

    def get_audit(self, request_id: UUID) -> dict | None:
        with self._session.cursor() as cursor:
            cursor.execute(
                "SELECT actor_id, action FROM baios_tenant_audit WHERE tenant_id = %s AND request_id = %s",
                (self._context.tenant_id, request_id),
            )
            return cursor.fetchone()
