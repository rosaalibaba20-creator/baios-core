from dataclasses import astuple

from domains.contracts.repositories.contract_repository import ContractRepository
from infrastructure.database.mappers.contract_mapper import ContractMapper
from infrastructure.database.models.contract_model import ContractModel


_INSERT_CONTRACT = """
    INSERT INTO baios_contracts
        (id, customer_id, title, start_date, end_date, created_at, updated_at)
    VALUES (%s, %s, %s, %s, %s, %s, %s)
"""


class PostgresContractRepository(ContractRepository):
    def __init__(self, session):
        self.session = session

    def insert_if_absent(self, contract):
        model = ContractMapper.to_model(contract)
        with self.session.cursor() as cursor:
            cursor.execute(
                _INSERT_CONTRACT + "ON CONFLICT (id) DO NOTHING RETURNING id",
                astuple(model),
            )
            return cursor.fetchone() is not None

    def save(self, contract):
        model = ContractMapper.to_model(contract)
        with self.session.cursor() as cursor:
            cursor.execute(
                _INSERT_CONTRACT + """
                ON CONFLICT (id) DO UPDATE SET
                    customer_id = EXCLUDED.customer_id,
                    title = EXCLUDED.title,
                    start_date = EXCLUDED.start_date,
                    end_date = EXCLUDED.end_date,
                    created_at = EXCLUDED.created_at,
                    updated_at = EXCLUDED.updated_at
                """,
                astuple(model),
            )

    def get_by_id(self, contract_id):
        with self.session.cursor() as cursor:
            cursor.execute(
                "SELECT * FROM baios_contracts WHERE id = %s", (contract_id,)
            )
            row = cursor.fetchone()

        if row is None:
            return None

        return ContractMapper.to_entity(ContractModel(**row))

    def delete(self, contract_id):
        with self.session.cursor() as cursor:
            cursor.execute(
                "DELETE FROM baios_contracts WHERE id = %s RETURNING *",
                (contract_id,),
            )
            row = cursor.fetchone()

        if row is None:
            return None

        return ContractMapper.to_entity(ContractModel(**row))
