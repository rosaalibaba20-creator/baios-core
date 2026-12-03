"""Opt-in PostgreSQL foundation for scoped Sandbox persistence."""

from uuid import UUID

from psycopg import sql
from psycopg.types.json import Jsonb

from shared.tenant_context import TenantContext
from shared.tenant_resource_scope import TenantResourceKey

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
        PRIMARY KEY (tenant_id, request_id)
    )
    """,
)


def _require_transaction(session):
    if not session.is_active():
        raise RuntimeError("Tenant schema changes require an active transaction")


def create_tenant_schema(session):
    _require_transaction(session)
    with session.cursor() as cursor:
        for statement in _SCHEMA:
            cursor.execute(statement)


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
