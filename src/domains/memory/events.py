"""Domain events for consent-governed Business Memory (reference IDs only, no raw values/PII)."""

from datetime import datetime
from uuid import UUID

from shared.events.domain_event import DomainEvent


class BusinessMemoryRecorded(DomainEvent):
    """Emitted when a tenant-scoped business memory entry is durably persisted."""

    event_type = "BusinessMemoryRecorded"

    def __init__(
        self,
        tenant_id: UUID,
        memory_id: UUID,
        kind: str,
        key: str,
        purpose: str,
        policy_version: str,
        *,
        event_id: str,
        occurred_at: datetime,
        version=None,
        correlation_id=None,
        causation_id=None,
    ) -> None:
        super().__init__(
            event_id=event_id,
            occurred_at=occurred_at,
            version=version,
            correlation_id=correlation_id,
            causation_id=causation_id,
        )
        self.tenant_id = tenant_id
        self.memory_id = memory_id
        self.kind = kind
        self.key = key
        self.purpose = purpose
        self.policy_version = policy_version

    def to_payload(self) -> dict[str, object]:
        return {
            "tenant_id": str(self.tenant_id),
            "memory_id": str(self.memory_id),
            "kind": self.kind,
            "key": self.key,
            "purpose": self.purpose,
            "policy_version": self.policy_version,
        }

    @classmethod
    def from_payload(
        cls,
        payload,
        *,
        event_id,
        occurred_at,
        version=None,
        correlation_id=None,
        causation_id=None,
    ):
        return cls(
            UUID(payload["tenant_id"]),
            UUID(payload["memory_id"]),
            payload["kind"],
            payload["key"],
            payload["purpose"],
            payload["policy_version"],
            event_id=event_id,
            occurred_at=occurred_at,
            version=version,
            correlation_id=correlation_id,
            causation_id=causation_id,
        )


class BusinessMemoryConsentRevoked(DomainEvent):
    """Emitted when consent for a business memory entry is irreversibly revoked."""

    event_type = "BusinessMemoryConsentRevoked"

    def __init__(
        self,
        tenant_id: UUID,
        memory_id: UUID,
        consent_id: UUID,
        *,
        event_id: str,
        occurred_at: datetime,
        version=None,
        correlation_id=None,
        causation_id=None,
    ) -> None:
        super().__init__(
            event_id=event_id,
            occurred_at=occurred_at,
            version=version,
            correlation_id=correlation_id,
            causation_id=causation_id,
        )
        self.tenant_id = tenant_id
        self.memory_id = memory_id
        self.consent_id = consent_id

    def to_payload(self) -> dict[str, object]:
        return {
            "tenant_id": str(self.tenant_id),
            "memory_id": str(self.memory_id),
            "consent_id": str(self.consent_id),
        }

    @classmethod
    def from_payload(
        cls,
        payload,
        *,
        event_id,
        occurred_at,
        version=None,
        correlation_id=None,
        causation_id=None,
    ):
        return cls(
            UUID(payload["tenant_id"]),
            UUID(payload["memory_id"]),
            UUID(payload["consent_id"]),
            event_id=event_id,
            occurred_at=occurred_at,
            version=version,
            correlation_id=correlation_id,
            causation_id=causation_id,
        )
