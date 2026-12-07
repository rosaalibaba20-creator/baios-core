from uuid import UUID

from shared.events.domain_event import DomainEvent


class ClubMemberEnrolled(DomainEvent):
    event_type = "ClubMemberEnrolled"

    def __init__(
        self,
        member_id: UUID,
        *,
        event_id,
        occurred_at,
        version=None,
        correlation_id=None,
        causation_id=None,
    ):
        super().__init__(
            event_id=event_id,
            occurred_at=occurred_at,
            version=version,
            correlation_id=correlation_id,
            causation_id=causation_id,
        )
        self.member_id = member_id

    def to_payload(self) -> dict[str, object]:
        return {"member_id": str(self.member_id)}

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
            UUID(payload["member_id"]),
            event_id=event_id,
            occurred_at=occurred_at,
            version=version,
            correlation_id=correlation_id,
            causation_id=causation_id,
        )


class ClubActivityRecorded(DomainEvent):
    event_type = "ClubActivityRecorded"

    def __init__(
        self,
        member_id: UUID,
        activity_id: UUID,
        kind: str,
        *,
        event_id,
        occurred_at,
        version=None,
        correlation_id=None,
        causation_id=None,
    ):
        super().__init__(
            event_id=event_id,
            occurred_at=occurred_at,
            version=version,
            correlation_id=correlation_id,
            causation_id=causation_id,
        )
        self.member_id = member_id
        self.activity_id = activity_id
        self.kind = kind

    def to_payload(self) -> dict[str, object]:
        return {
            "member_id": str(self.member_id), "activity_id": str(self.activity_id), "kind": self.kind,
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
            UUID(payload["member_id"]), UUID(payload["activity_id"]), payload["kind"],
            event_id=event_id, occurred_at=occurred_at,
            version=version, correlation_id=correlation_id, causation_id=causation_id,
        )
