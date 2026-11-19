from uuid import uuid4

from application.commands.create_contract import CreateContractCommand
from domains.contracts.entities.contract import Contract
from infrastructure.database.unit_of_work import UnitOfWork
from infrastructure.outbox.outbox_message import OutboxMessage


class CreateContractUseCase:
    def __init__(
        self,
        contract_repository,
        unit_of_work: UnitOfWork,
        outbox_repository,
        process_outbox_message=None,
    ):
        self.contract_repository = contract_repository
        self.unit_of_work = unit_of_work
        self.outbox_repository = outbox_repository
        self.process_outbox_message = process_outbox_message

    def execute(self, command: CreateContractCommand):
        message_id = str(uuid4())

        def operation():
            contract = Contract(
                title=command.title,
                start_date=command.start_date,
                end_date=command.end_date,
                customer=command.customer_id,
            )
            contract.id = command.contract_id
            self.contract_repository.save(contract)
            self.outbox_repository.save(
                OutboxMessage(
                    message_id=message_id,
                    event_type="ContractCreated",
                    payload={"contract_id": contract.id},
                )
            )
            return contract

        contract = self.unit_of_work.run(operation)
        if self.process_outbox_message is not None:
            self.process_outbox_message(message_id)

        return contract
