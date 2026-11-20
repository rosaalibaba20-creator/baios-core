from shared.events.domain_event import DomainEvent


class ContractCreated(DomainEvent):
    event_type = "ContractCreated"

    def __init__(self, contract_id, *, event_id=None, occurred_at=None):
        super().__init__(event_id=event_id, occurred_at=occurred_at)
        self.contract_id = contract_id

    def to_payload(self) -> dict[str, object]:
        return {"contract_id": self.contract_id}

    @classmethod
    def from_payload(cls, payload, *, event_id, occurred_at):
        return cls(payload["contract_id"], event_id=event_id, occurred_at=occurred_at)
