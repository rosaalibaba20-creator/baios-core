from shared.events.domain_event import DomainEvent


class ContractCreated(DomainEvent):
    event_type = "ContractCreated"

    def __init__(
        self,
        contract_id,
        *,
        event_id=None,
        occurred_at=None,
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
        self.contract_id = contract_id

    def to_payload(self) -> dict[str, object]:
        return {"contract_id": self.contract_id}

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
            payload["contract_id"],
            event_id=event_id,
            occurred_at=occurred_at,
            version=version,
            correlation_id=correlation_id,
            causation_id=causation_id,
        )
