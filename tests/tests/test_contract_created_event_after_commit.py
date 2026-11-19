from application.commands.create_contract import CreateContractCommand
from bootstrap.container import Container
from domains.contracts.events.contract_created import ContractCreated


def test_contract_created_event_is_dispatched_after_commit():
    container = Container()
    observed = []

    def observe_event(event):
        assert not container.unit_of_work.is_active()
        contract = container.contract_repository.get_by_id(event.contract_id)
        message = container.outbox_repository.get_by_id(event.event_id)
        assert contract is not None
        assert event.occurred_at == message.created_at
        observed.append(event)

    container.bus.subscribe(ContractCreated, observe_event)
    command = CreateContractCommand(
        contract_id="C-9100",
        customer_id="CU-010",
        title="Test Insurance",
        start_date="2026-10-01",
        end_date="2027-10-01",
    )

    contract = container.create_contract_handler.handle(command)

    assert contract.id == "C-9100"
    assert [event.contract_id for event in observed] == [contract.id]
    message = container.outbox_repository.get_by_id(observed[0].event_id)
    assert message.is_processed()
    assert container.outbox_processor.process_pending() == 0


def test_dispatch_failure_keeps_the_committed_contract_and_message_for_retry():
    container = Container()
    attempts = []

    def fail_once(event):
        attempts.append(event.event_id)
        if len(attempts) == 1:
            raise RuntimeError("Event handler unavailable")

    container.bus.subscribe(ContractCreated, fail_once)
    command = CreateContractCommand(
        contract_id="C-9300",
        customer_id="CU-012",
        title="Retry Test",
        start_date="2026-10-01",
        end_date="2027-10-01",
    )

    container.create_contract_handler.handle(command)

    assert container.contract_repository.get_by_id(command.contract_id)
    message, = container.outbox_repository.get_unprocessed()
    assert message.attempt_count == 1
    assert message.last_error == "Event handler unavailable"
    assert container.outbox_processor.process_pending() == 1
    assert attempts == [message.message_id, message.message_id]
    assert message.is_processed()
