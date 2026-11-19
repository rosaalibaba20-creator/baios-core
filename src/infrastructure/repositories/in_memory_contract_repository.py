from domains.contracts.repositories.contract_repository import ContractRepository
from infrastructure.database.mappers.contract_mapper import ContractMapper
from infrastructure.database.memory_store import InMemoryStore


class InMemoryContractRepository(ContractRepository):
    def __init__(self, store=None):
        self.store = store if store is not None else InMemoryStore()

    def insert_if_absent(self, contract):
        model = ContractMapper.to_model(contract)
        with self.store.table("contracts") as contracts:
            if model.id in contracts:
                return False
            contracts[model.id] = model
        return True

    def save(self, contract):
        model = ContractMapper.to_model(contract)
        with self.store.table("contracts") as contracts:
            contracts[model.id] = model

    def get_by_id(self, contract_id):
        with self.store.table("contracts") as contracts:
            model = contracts.get(contract_id)

        if model is None:
            return None

        return ContractMapper.to_entity(model)

    def delete(self, contract_id):
        with self.store.table("contracts") as contracts:
            model = contracts.pop(contract_id, None)

        if model is None:
            return None

        return ContractMapper.to_entity(model)
