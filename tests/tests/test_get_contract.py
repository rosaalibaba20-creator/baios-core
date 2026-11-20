from application.commands.create_contract import CreateContractCommand
from bootstrap.container import Container
from domains.contracts.events.contract_created import ContractCreated


def test_memory_reads_a_stored_contract_through_application():
    container = Container(backend="memory")
    command = CreateContractCommand(
        contract_id="C-MEMORY-READ",
        customer_id="CU-TEST",
        title="قرارداد آزمایشی",
        start_date="2026-11-01",
        end_date="2027-11-01",
    )
    created = container.get_create_contract_handler().handle(command)
    query = container.get_contract_use_case
    read_events = []
    container.bus.subscribe(ContractCreated, read_events.append)

    assert vars(query.execute(created.id)) == vars(created)
    assert query.execute("C-MEMORY-UNKNOWN") is None
    assert read_events == []
