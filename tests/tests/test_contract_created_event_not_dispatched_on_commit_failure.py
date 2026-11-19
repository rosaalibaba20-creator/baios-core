import pytest

from application.commands.create_contract import CreateContractCommand
from bootstrap.container import Container
from domains.contracts.events.contract_created import ContractCreated


@pytest.mark.parametrize("failure", ["commit", "outbox"])
def test_contract_and_event_are_rolled_back_together(monkeypatch, failure):
    container = Container()
    events = []
    container.bus.subscribe(ContractCreated, events.append)
    command = CreateContractCommand(
        contract_id="C-9200",
        customer_id="CU-011",
        title="Commit Failure Test",
        start_date="2026-11-01",
        end_date="2027-11-01",
    )

    def fail_commit():
        assert container.contract_repository.get_by_id(command.contract_id)
        assert len(container.outbox_repository.get_unprocessed()) == 1
        raise RuntimeError("Commit failed")

    def fail_outbox(message):
        assert container.contract_repository.get_by_id(command.contract_id)
        raise RuntimeError("Outbox write failed")

    with monkeypatch.context() as patches:
        if failure == "commit":
            patches.setattr(container.unit_of_work.transaction, "commit", fail_commit)
        else:
            patches.setattr(container.outbox_repository, "save", fail_outbox)

        with pytest.raises(RuntimeError, match="failed"):
            container.create_contract_handler.handle(command)

    assert not container.unit_of_work.is_active()
    assert container.contract_repository.get_by_id(command.contract_id) is None
    assert container.outbox_repository.get_unprocessed() == []
    assert events == []

    original = container.create_contract_handler.handle(command)
    replay = container.create_contract_handler.handle(command)

    assert vars(replay) == vars(original)
    event, = events
    assert event.contract_id == original.id
    assert container.outbox_repository.get_by_id(event.event_id).is_processed()
