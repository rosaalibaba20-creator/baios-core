from shared.events.domain_event import DomainEvent


class RenewalFollowUpRecorded(DomainEvent):
    event_type = "RenewalFollowUpRecorded"

    def __init__(self, policy_id, *, event_id, occurred_at):
        super().__init__(event_id=event_id, occurred_at=occurred_at)
        self.policy_id = policy_id

    def to_payload(self) -> dict[str, object]:
        return {"policy_id": self.policy_id}

    @classmethod
    def from_payload(cls, payload, *, event_id, occurred_at):
        return cls(payload["policy_id"], event_id=event_id, occurred_at=occurred_at)
