from domains.contracts.entities.contract import Contract
from domains.contracts.repositories.contract_repository import ContractRepository


class GetContractUseCase:
    """Read a stored contract by its identifier."""

    def __init__(self, contract_repository: ContractRepository):
        self.contract_repository = contract_repository

    def execute(self, contract_id: str) -> Contract | None:
        return self.contract_repository.get_by_id(contract_id)
