from datetime import UTC, datetime

import pytest

from domains.contracts.events.contract_created import ContractCreated
from infrastructure.outbox.outbox_message import OutboxMessage
from shared.events.domain_event import DomainEvent


def test_contract_created_uses_shared_event_metadata():
    event = ContractCreated("C-KERNEL")

    assert isinstance(event, DomainEvent)
    assert event.event_id is None
    assert event.occurred_at.tzinfo is UTC
    assert event.event_type == "ContractCreated"
    assert event.to_payload() == {"contract_id": "C-KERNEL"}
    with pytest.raises(ValueError, match="requires an event ID"):
        OutboxMessage.from_event(event)


def test_outbox_message_preserves_domain_event_identity_and_time():
    occurred_at = datetime(2026, 11, 20, tzinfo=UTC)
    event = ContractCreated("C-KERNEL", event_id="MSG-KERNEL", occurred_at=occurred_at)

    message = OutboxMessage.from_event(event)

    assert message.message_id == "MSG-KERNEL"
    assert message.created_at == occurred_at
    assert message.event_type == "ContractCreated"
    assert message.payload == {"contract_id": "C-KERNEL"}
