"""Application use cases for consent-governed, tenant-isolated Business Memory."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID, uuid4

from application.use_cases.authorize_tenant_action import authorize_tenant_action
from domains.memory.events import BusinessMemoryConsentRevoked, BusinessMemoryRecorded
from domains.memory.memory_entry import MemoryConsent, MemoryEntry, MemoryKind
from infrastructure.outbox.outbox_message import OutboxMessage
from shared.tenant_context import TenantContext


class MemoryConsentRequired(PermissionError):
    """Raised when an active, purpose-valid consent is missing or revoked."""


class MemoryNotFound(LookupError):
    """Raised when a requested memory entry does not exist in the caller's tenant."""


class MemoryConflict(ValueError):
    """Raised when a memory_id is replayed with conflicting content."""


class BusinessMemoryRepository(Protocol):
    """Port for tenant-scoped business memory persistence."""

    def insert_entry(self, entry: MemoryEntry) -> tuple[bool, MemoryEntry]:
        """Insert a memory entry; return (inserted, stored_entry)."""

    def get_entry(self, context: TenantContext, memory_id: UUID) -> MemoryEntry | None:
        """Fetch a memory entry scoped strictly to context.tenant_id."""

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
        """List active (unrevoked, unexpired) entries scoped to context.tenant_id."""

    def revoke_consent(
        self,
        context: TenantContext,
        memory_id: UUID,
        *,
        revoked_by: UUID,
        revoked_at: datetime,
    ) -> tuple[bool, MemoryEntry] | None:
        """Revoke consent for memory_id in context.tenant_id; return (changed, entry) or None."""


class BusinessMemoryService:
    """Enforces tenant isolation, role policy, consent validity, and atomic Outbox writes."""

    def __init__(
        self,
        repository: BusinessMemoryRepository,
        unit_of_work,
        outbox_repository,
        *,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.repository = repository
        self.unit_of_work = unit_of_work
        self.outbox_repository = outbox_repository
        self._clock = clock if clock is not None else (lambda: datetime.now(UTC))

    def record_memory(
        self,
        context: TenantContext,
        *,
        actor_kind: str,
        role: str,
        memory_id: UUID,
        subject_id: UUID | None,
        kind: MemoryKind,
        key: str,
        value: str,
        consent: MemoryConsent,
        request_id: UUID,
        required_purpose: str | None = None,
    ) -> MemoryEntry:
        """Persist a new tenant-scoped business memory entry only with active consent."""
        authorize_tenant_action(
            context,
            actor_kind=actor_kind,
            role=role,
            resource_tenant=context.tenant_id,
            action="memory.write",
        )
        now = self._clock()
        if not isinstance(consent, MemoryConsent) or not consent.is_active(
            at=now, required_purpose=required_purpose
        ):
            raise MemoryConsentRequired("Active business memory consent is required")

        entry = MemoryEntry(
            memory_id=memory_id,
            tenant_id=context.tenant_id,
            subject_id=subject_id,
            kind=kind,
            key=key,
            value=value,
            consent=consent,
            created_by=context.actor_id,
            created_at=now,
            updated_at=now,
        )

        def operation() -> MemoryEntry:
            inserted, stored = self.repository.insert_entry(entry)
            if not inserted:
                if (
                    stored.subject_id,
                    stored.kind,
                    stored.key,
                    stored.value,
                    stored.consent.purpose,
                    stored.consent.policy_version,
                ) != (
                    entry.subject_id,
                    entry.kind,
                    entry.key,
                    entry.value,
                    entry.consent.purpose,
                    entry.consent.policy_version,
                ):
                    raise MemoryConflict("Memory ID already exists with different payload")
                if not stored.consent.is_active(at=now, required_purpose=required_purpose):
                    raise MemoryConsentRequired("Business memory consent is inactive or revoked")
                return stored

            event = BusinessMemoryRecorded(
                tenant_id=entry.tenant_id,
                memory_id=entry.memory_id,
                kind=entry.kind,
                key=entry.key,
                purpose=entry.consent.purpose,
                policy_version=entry.consent.policy_version,
                event_id=str(uuid4()),
                occurred_at=entry.created_at,
            )
            self.outbox_repository.save(OutboxMessage.from_event(event, request_id=request_id))
            return stored

        return self.unit_of_work.run(operation)

    def get_memory(
        self,
        context: TenantContext,
        *,
        actor_kind: str,
        role: str,
        memory_id: UUID,
        required_purpose: str | None = None,
        as_of: datetime | None = None,
    ) -> MemoryEntry | None:
        """Read a memory entry only if it belongs to the tenant and has active consent."""
        authorize_tenant_action(
            context,
            actor_kind=actor_kind,
            role=role,
            resource_tenant=context.tenant_id,
            action="memory.read",
        )
        now = as_of if as_of is not None else self._clock()
        entry = self.repository.get_entry(context, memory_id)
        if entry is None:
            return None
        context.require_tenant(entry.tenant_id)
        if not entry.consent.is_active(at=now, required_purpose=required_purpose):
            return None
        return entry

    def list_active_memories(
        self,
        context: TenantContext,
        *,
        actor_kind: str,
        role: str,
        kind: MemoryKind | None = None,
        subject_id: UUID | None = None,
        required_purpose: str | None = None,
        limit: int = 50,
        offset: int = 0,
        as_of: datetime | None = None,
    ) -> list[MemoryEntry]:
        """List active memories scoped strictly to the authenticated tenant."""
        authorize_tenant_action(
            context,
            actor_kind=actor_kind,
            role=role,
            resource_tenant=context.tenant_id,
            action="memory.read",
        )
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Invalid memory pagination limit")
        if type(offset) is not int or not 0 <= offset <= 2147483647:
            raise ValueError("Invalid memory pagination offset")
        now = as_of if as_of is not None else self._clock()
        if not isinstance(now, datetime) or now.tzinfo is None:
            raise ValueError("as_of must be a timezone-aware datetime")
        now = now.astimezone(UTC)
        return self.repository.list_active_entries(
            context,
            as_of=now,
            kind=kind,
            subject_id=subject_id,
            required_purpose=required_purpose,
            limit=limit,
            offset=offset,
        )

    def revoke_consent(
        self,
        context: TenantContext,
        *,
        actor_kind: str,
        role: str,
        memory_id: UUID,
        request_id: UUID,
    ) -> MemoryEntry:
        """Irreversibly revoke consent for a tenant memory entry and emit an Outbox event."""
        authorize_tenant_action(
            context,
            actor_kind=actor_kind,
            role=role,
            resource_tenant=context.tenant_id,
            action="memory.revoke",
        )
        now = self._clock()

        def operation() -> MemoryEntry:
            result = self.repository.revoke_consent(
                context,
                memory_id,
                revoked_by=context.actor_id,
                revoked_at=now,
            )
            if result is None:
                raise MemoryNotFound("Memory entry not found")
            changed, updated = result
            if changed:
                event = BusinessMemoryConsentRevoked(
                    tenant_id=updated.tenant_id,
                    memory_id=updated.memory_id,
                    consent_id=updated.consent.consent_id,
                    event_id=str(uuid4()),
                    occurred_at=updated.consent.revoked_at or now,
                )
                self.outbox_repository.save(OutboxMessage.from_event(event, request_id=request_id))
            return updated

        return self.unit_of_work.run(operation)
