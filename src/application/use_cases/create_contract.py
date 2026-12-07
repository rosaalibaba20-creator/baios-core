from datetime import date
from uuid import uuid4

from application.commands.create_contract import CreateContractCommand
from domains.contracts.entities.contract import Contract, ContractValidationError
from domains.contracts.events.contract_created import ContractCreated
from infrastructure.database.unit_of_work import UnitOfWork
from infrastructure.outbox.outbox_message import OutboxMessage


class ContractCreationConflict(ValueError):
    """The contract ID already belongs to a creation with different details."""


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
        for field in ("contract_id", "customer_id"):
            value = getattr(command, field)
            if not isinstance(value, str) or not value.strip():
                raise ContractValidationError(f"{field} must contain non-whitespace text.")

        candidate = Contract(
            title=command.title,
            start_date=command.start_date,
            end_date=command.end_date,
            customer=command.customer_id,
        )
        candidate.id = command.contract_id

        def operation():
            if not self.contract_repository.insert_if_absent(candidate):
                stored = self.contract_repository.get_by_id(candidate.id)
                if stored is None:
                    raise RuntimeError(
                        f"Contract {candidate.id!r} disappeared during creation. Retry the request."
                    )
                if _creation_details(stored) != _creation_details(candidate):
                    raise ContractCreationConflict(
                        f"Contract {candidate.id!r} already exists with different details"
                    )
                return stored, None

            event = ContractCreated(
                candidate.id,
                event_id=str(uuid4()),
                correlation_id=command.request_id,
            )
            self.outbox_repository.save(OutboxMessage.from_event(event, request_id=command.request_id))
            return candidate, event.event_id

        contract, message_id = self.unit_of_work.run(operation)
        if message_id is not None and self.process_outbox_message is not None:
            self.process_outbox_message(message_id)

        return contract


def _creation_details(contract):
    # PostgreSQL stores dates as text. Accept the matching Python date on replay.
    dates = tuple(
        value.isoformat() if type(value) is date else value
        for value in (contract.start_date, contract.end_date)
    )
    return contract.customer, contract.title, dates
