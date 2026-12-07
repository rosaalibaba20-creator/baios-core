"""Opt-in PostgreSQL backing for tenant-isolated, consent-governed Business Memory."""

from datetime import UTC, datetime
from uuid import UUID

from domains.memory.memory_entry import MemoryConsent, MemoryEntry, MemoryKind
from infrastructure.tenancy.postgres import PostgresTenantRepository
from shared.tenant_context import TenantContext
from shared.tenant_resource_scope import TenantResourceKey


_SCHEMA = (
    """
    CREATE TABLE baios_tenant_business_memories (
        tenant_id uuid NOT NULL CHECK (tenant_id <> '00000000-0000-0000-0000-000000000000'),
        memory_id uuid NOT NULL CHECK (memory_id <> '00000000-0000-0000-0000-000000000000'),
        subject_id uuid,
        kind text NOT NULL CHECK (kind IN ('preference', 'instruction', 'policy_note', 'operational_fact')),
        memory_key text NOT NULL,
        memory_value text NOT NULL,
        consent_id uuid NOT NULL CHECK (consent_id <> '00000000-0000-0000-0000-000000000000'),
        purpose text NOT NULL,
        policy_version text NOT NULL,
        granted_by uuid NOT NULL CHECK (granted_by <> '00000000-0000-0000-0000-000000000000'),
        granted_at timestamptz NOT NULL,
        expires_at timestamptz,
        revoked_at timestamptz,
        revoked_by uuid,
        created_by uuid NOT NULL CHECK (created_by <> '00000000-0000-0000-0000-000000000000'),
        created_at timestamptz NOT NULL,
        updated_at timestamptz NOT NULL,
        PRIMARY KEY (tenant_id, memory_id),
        CHECK (expires_at IS NULL OR expires_at > granted_at),
        CHECK ((revoked_at IS NULL) = (revoked_by IS NULL))
    )
    """,
    """
    CREATE INDEX baios_tenant_memory_active_idx
        ON baios_tenant_business_memories (tenant_id, created_at DESC, memory_id DESC)
        WHERE revoked_at IS NULL
    """,
    """
    ALTER TABLE baios_tenant_outbox
        ADD COLUMN IF NOT EXISTS request_id uuid,
        ADD COLUMN IF NOT EXISTS payload jsonb NOT NULL DEFAULT '{}'::jsonb,
        ADD COLUMN IF NOT EXISTS created_at timestamptz
    """,
)


def create_tenant_memory_schema(session) -> None:
    """Create the opt-in tenant Business Memory schema inside an active transaction."""
    if not session.is_active():
        raise RuntimeError("Tenant Business Memory migrations require an active transaction")
    with session.cursor() as cursor:
        for statement in _SCHEMA:
            cursor.execute(statement)


def _entry_from_row(row: dict) -> MemoryEntry:
    consent = MemoryConsent(
        consent_id=row["consent_id"],
        purpose=row["purpose"],
        policy_version=row["policy_version"],
        granted_by=row["granted_by"],
        granted_at=row["granted_at"].astimezone(UTC),
        expires_at=row["expires_at"].astimezone(UTC) if row["expires_at"] is not None else None,
        revoked_at=row["revoked_at"].astimezone(UTC) if row["revoked_at"] is not None else None,
        revoked_by=row["revoked_by"],
    )
    return MemoryEntry(
        memory_id=row["memory_id"],
        tenant_id=row["tenant_id"],
        subject_id=row["subject_id"],
        kind=row["kind"],
        key=row["memory_key"],
        value=row["memory_value"],
        consent=consent,
        created_by=row["created_by"],
        created_at=row["created_at"].astimezone(UTC),
        updated_at=row["updated_at"].astimezone(UTC),
    )


class PostgresTenantMemoryRepository:
    """PostgreSQL repository enforcing server-side TenantContext isolation on every query."""

    def __init__(self, session, context: TenantContext) -> None:
        self.session = session
        self.scope = PostgresTenantRepository(session, context)
        self.tenant_id = context.tenant_id

    def insert_entry(self, entry: MemoryEntry) -> tuple[bool, MemoryEntry]:
        if not self.session.is_active():
            raise RuntimeError("Tenant memory write requires an active transaction")
        self.scope._context.require_tenant(entry.tenant_id)
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO baios_tenant_business_memories (
                    tenant_id, memory_id, subject_id, kind, memory_key, memory_value,
                    consent_id, purpose, policy_version, granted_by, granted_at,
                    expires_at, revoked_at, revoked_by, created_by, created_at, updated_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (tenant_id, memory_id) DO NOTHING
                """,
                (
                    self.tenant_id,
                    entry.memory_id,
                    entry.subject_id,
                    entry.kind,
                    entry.key,
                    entry.value,
                    entry.consent.consent_id,
                    entry.consent.purpose,
                    entry.consent.policy_version,
                    entry.consent.granted_by,
                    entry.consent.granted_at,
                    entry.consent.expires_at,
                    entry.consent.revoked_at,
                    entry.consent.revoked_by,
                    entry.created_by,
                    entry.created_at,
                    entry.updated_at,
                ),
            )
            if cursor.rowcount:
                self.scope.insert_resource(
                    TenantResourceKey(self.tenant_id, entry.memory_id),
                    {"kind": "business_memory"},
                )
                return True, entry

            cursor.execute(
                """
                SELECT tenant_id, memory_id, subject_id, kind, memory_key, memory_value,
                       consent_id, purpose, policy_version, granted_by, granted_at,
                       expires_at, revoked_at, revoked_by, created_by, created_at, updated_at
                FROM baios_tenant_business_memories
                WHERE tenant_id = %s AND memory_id = %s
                """,
                (self.tenant_id, entry.memory_id),
            )
            return False, _entry_from_row(cursor.fetchone())

    def get_entry(self, context: TenantContext, memory_id: UUID) -> MemoryEntry | None:
        context.require_tenant(self.tenant_id)
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                SELECT tenant_id, memory_id, subject_id, kind, memory_key, memory_value,
                       consent_id, purpose, policy_version, granted_by, granted_at,
                       expires_at, revoked_at, revoked_by, created_by, created_at, updated_at
                FROM baios_tenant_business_memories
                WHERE tenant_id = %s AND memory_id = %s
                """,
                (self.tenant_id, memory_id),
            )
            row = cursor.fetchone()
        return _entry_from_row(row) if row is not None else None

    def list_active_entries(
        self,
        context: TenantContext,
        *,
        as_of: datetime,
        kind: MemoryKind | None = None,
        subject_id: UUID | None = None,
        required_purpose: str | None = None,
        limit: int,
        offset: int,
    ) -> list[MemoryEntry]:
        context.require_tenant(self.tenant_id)
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                SELECT tenant_id, memory_id, subject_id, kind, memory_key, memory_value,
                       consent_id, purpose, policy_version, granted_by, granted_at,
                       expires_at, revoked_at, revoked_by, created_by, created_at, updated_at
                FROM baios_tenant_business_memories
                WHERE tenant_id = %s
                  AND revoked_at IS NULL
                  AND granted_at <= %s
                  AND (expires_at IS NULL OR expires_at > %s)
                  AND (%s::text IS NULL OR kind = %s)
                  AND (%s::uuid IS NULL OR subject_id = %s)
                  AND (%s::text IS NULL OR purpose = %s)
                ORDER BY created_at DESC, memory_id DESC
                LIMIT %s OFFSET %s
                """,
                (
                    self.tenant_id,
                    as_of,
                    as_of,
                    kind,
                    kind,
                    subject_id,
                    subject_id,
                    required_purpose,
                    required_purpose,
                    limit,
                    offset,
                ),
            )
            return [_entry_from_row(row) for row in cursor]

    def revoke_consent(
        self,
        context: TenantContext,
        memory_id: UUID,
        *,
        revoked_by: UUID,
        revoked_at: datetime,
    ) -> tuple[bool, MemoryEntry] | None:
        if not self.session.is_active():
            raise RuntimeError("Tenant consent revocation requires an active transaction")
        context.require_tenant(self.tenant_id)
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                SELECT tenant_id, memory_id, subject_id, kind, memory_key, memory_value,
                       consent_id, purpose, policy_version, granted_by, granted_at,
                       expires_at, revoked_at, revoked_by, created_by, created_at, updated_at
                FROM baios_tenant_business_memories
                WHERE tenant_id = %s AND memory_id = %s
                FOR UPDATE
                """,
                (self.tenant_id, memory_id),
            )
            row = cursor.fetchone()
            if row is None:
                return None
            existing = _entry_from_row(row)
            if existing.consent.revoked_at is not None:
                return False, existing
            updated = existing.with_revoked_consent(actor_id=revoked_by, at=revoked_at)
            cursor.execute(
                """
                UPDATE baios_tenant_business_memories
                SET revoked_at = %s, revoked_by = %s, updated_at = %s
                WHERE tenant_id = %s AND memory_id = %s
                """,
                (
                    updated.consent.revoked_at,
                    updated.consent.revoked_by,
                    updated.updated_at,
                    self.tenant_id,
                    memory_id,
                ),
            )
            return True, updated


class TenantMemoryOutbox:
    """Tenant-scoped Outbox adapter writing Business Memory events to baios_tenant_outbox."""

    def __init__(self, scope: PostgresTenantRepository, tenant_id: UUID) -> None:
        self.scope = scope
        self.tenant_id = tenant_id

    def save(self, message) -> None:
        self.scope.add_event_envelope(
            TenantResourceKey(self.tenant_id, UUID(message.payload["memory_id"])),
            UUID(message.message_id),
            message.event_type,
            message.request_id,
            message.payload,
            message.created_at,
        )
