from typing import Literal

from domains.contracts.entities.contract import Contract
from domains.contracts.repositories.contract_repository import ContractRepository
from shared.result import Failure, Result, Success


class GetContractUseCase:
    """Read a stored contract by its identifier."""

    def __init__(self, contract_repository: ContractRepository):
        self.contract_repository = contract_repository

    def execute(self, contract_id: str) -> Contract | None:
        return self.contract_repository.get_by_id(contract_id)

    def lookup(self, contract_id: str) -> Result[Contract, Literal["contract_not_found"]]:
        contract = self.execute(contract_id)
        if contract is None:
            return Failure("contract_not_found")
        return Success(contract)
