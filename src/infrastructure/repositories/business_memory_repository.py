"""In-memory tenant-scoped Business Memory repository backed by InMemoryStore."""

from datetime import datetime
from uuid import UUID

from domains.memory.memory_entry import MemoryEntry, MemoryKind
from infrastructure.database.memory_store import InMemoryStore
from shared.tenant_context import TenantContext


class InMemoryBusinessMemoryRepository:
    """Thread-safe, transactional in-memory repository keyed by (tenant_id, memory_id)."""

    def __init__(self, store: InMemoryStore | None = None) -> None:
        self.store = store if store is not None else InMemoryStore()

    def insert_entry(self, entry: MemoryEntry) -> tuple[bool, MemoryEntry]:
        if not self.store.is_active():
            raise RuntimeError("Active unit of work required for business memory write")
        key = (entry.tenant_id, entry.memory_id)
        with self.store.table("tenant_business_memories") as records:
            existing = records.get(key)
            if existing is not None:
                return False, existing
            records[key] = entry
            return True, entry

    def get_entry(self, context: TenantContext, memory_id: UUID) -> MemoryEntry | None:
        with self.store.table("tenant_business_memories") as records:
            entry = records.get((context.tenant_id, memory_id))
            if entry is None:
                return None
            context.require_tenant(entry.tenant_id)
            return entry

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
        with self.store.table("tenant_business_memories") as records:
            matching = [
                entry
                for (tenant_id, _memory_id), entry in records.items()
                if tenant_id == context.tenant_id
                and (kind is None or entry.kind == kind)
                and (subject_id is None or entry.subject_id == subject_id)
                and entry.consent.is_active(at=as_of, required_purpose=required_purpose)
            ]
        matching.sort(key=lambda item: (item.created_at, item.memory_id), reverse=True)
        return matching[offset : offset + limit]

    def revoke_consent(
        self,
        context: TenantContext,
        memory_id: UUID,
        *,
        revoked_by: UUID,
        revoked_at: datetime,
    ) -> tuple[bool, MemoryEntry] | None:
        if not self.store.is_active():
            raise RuntimeError("Active unit of work required for consent revocation")
        key = (context.tenant_id, memory_id)
        with self.store.table("tenant_business_memories") as records:
            existing = records.get(key)
            if existing is None:
                return None
            context.require_tenant(existing.tenant_id)
            if existing.consent.revoked_at is not None:
                return False, existing
            updated = existing.with_revoked_consent(actor_id=revoked_by, at=revoked_at)
            records[key] = updated
            return True, updated
