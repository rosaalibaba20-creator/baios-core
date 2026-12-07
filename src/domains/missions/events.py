"""Domain events emitted by the Mission Engine (reference IDs only, no raw PII/secrets)."""

from datetime import datetime
from uuid import UUID

from shared.events.domain_event import DomainEvent


class MissionEnqueued(DomainEvent):
    event_type = "MissionEnqueued"

    def __init__(
        self,
        tenant_id: UUID,
        mission_id: UUID,
        mission_key: str,
        agent_level: str,
        risk_level: str,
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
        self.mission_id = mission_id
        self.mission_key = mission_key
        self.agent_level = agent_level
        self.risk_level = risk_level

    def to_payload(self) -> dict[str, object]:
        return {
            "tenant_id": str(self.tenant_id),
            "mission_id": str(self.mission_id),
            "mission_key": self.mission_key,
            "agent_level": self.agent_level,
            "risk_level": self.risk_level,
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
            UUID(payload["mission_id"]),
            payload["mission_key"],
            payload["agent_level"],
            payload["risk_level"],
            event_id=event_id,
            occurred_at=occurred_at,
            version=version,
            correlation_id=correlation_id,
            causation_id=causation_id,
        )


class MissionApprovalRequested(DomainEvent):
    event_type = "MissionApprovalRequested"

    def __init__(
        self,
        tenant_id: UUID,
        mission_id: UUID,
        requester_id: UUID,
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
        self.mission_id = mission_id
        self.requester_id = requester_id

    def to_payload(self) -> dict[str, object]:
        return {
            "tenant_id": str(self.tenant_id),
            "mission_id": str(self.mission_id),
            "requester_id": str(self.requester_id),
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
            UUID(payload["mission_id"]),
            UUID(payload["requester_id"]),
            event_id=event_id,
            occurred_at=occurred_at,
            version=version,
            correlation_id=correlation_id,
            causation_id=causation_id,
        )


class MissionApproved(DomainEvent):
    event_type = "MissionApproved"

    def __init__(
        self,
        tenant_id: UUID,
        mission_id: UUID,
        approver_id: UUID | None,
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
        self.mission_id = mission_id
        self.approver_id = approver_id

    def to_payload(self) -> dict[str, object]:
        return {
            "tenant_id": str(self.tenant_id),
            "mission_id": str(self.mission_id),
            "approver_id": str(self.approver_id) if self.approver_id is not None else None,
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
        approver = payload["approver_id"]
        return cls(
            UUID(payload["tenant_id"]),
            UUID(payload["mission_id"]),
            UUID(approver) if approver is not None else None,
            event_id=event_id,
            occurred_at=occurred_at,
            version=version,
            correlation_id=correlation_id,
            causation_id=causation_id,
        )


class MissionStarted(DomainEvent):
    event_type = "MissionStarted"

    def __init__(
        self,
        tenant_id: UUID,
        mission_id: UUID,
        worker_id: UUID,
        attempt: int,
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
        self.mission_id = mission_id
        self.worker_id = worker_id
        self.attempt = attempt

    def to_payload(self) -> dict[str, object]:
        return {
            "tenant_id": str(self.tenant_id),
            "mission_id": str(self.mission_id),
            "worker_id": str(self.worker_id),
            "attempt": self.attempt,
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
            UUID(payload["mission_id"]),
            UUID(payload["worker_id"]),
            payload["attempt"],
            event_id=event_id,
            occurred_at=occurred_at,
            version=version,
            correlation_id=correlation_id,
            causation_id=causation_id,
        )


class MissionCompleted(DomainEvent):
    event_type = "MissionCompleted"

    def __init__(
        self,
        tenant_id: UUID,
        mission_id: UUID,
        status: str,
        checkpoint_ref: str | None,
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
        self.mission_id = mission_id
        self.status = status
        self.checkpoint_ref = checkpoint_ref

    def to_payload(self) -> dict[str, object]:
        return {
            "tenant_id": str(self.tenant_id),
            "mission_id": str(self.mission_id),
            "status": self.status,
            "checkpoint_ref": self.checkpoint_ref,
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
            UUID(payload["mission_id"]),
            payload["status"],
            payload["checkpoint_ref"],
            event_id=event_id,
            occurred_at=occurred_at,
            version=version,
            correlation_id=correlation_id,
            causation_id=causation_id,
        )


class MissionCancelled(DomainEvent):
    event_type = "MissionCancelled"

    def __init__(
        self,
        tenant_id: UUID,
        mission_id: UUID,
        actor_id: UUID,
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
        self.mission_id = mission_id
        self.actor_id = actor_id

    def to_payload(self) -> dict[str, object]:
        return {
            "tenant_id": str(self.tenant_id),
            "mission_id": str(self.mission_id),
            "actor_id": str(self.actor_id),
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
            UUID(payload["mission_id"]),
            UUID(payload["actor_id"]),
            event_id=event_id,
            occurred_at=occurred_at,
            version=version,
            correlation_id=correlation_id,
            causation_id=causation_id,
        )
