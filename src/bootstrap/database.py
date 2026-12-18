from infrastructure.database.config import DatabaseConfig
from infrastructure.database.connection import DatabaseConnection
from infrastructure.database.session import DatabaseSession
from infrastructure.database.transaction import TransactionManager
from infrastructure.database.unit_of_work import UnitOfWork


class DatabaseProvider:
    def __init__(self, database_url=None, *, backend=None):
        self.config = DatabaseConfig(database_url)
        if backend is None:
            backend = "postgresql" if self.config.is_configured() else "memory"
        self.backend = backend

        if backend == "postgresql":
            from infrastructure.database.postgres import PostgresConnection, PostgresSession

            if not self.config.is_configured():
                raise ValueError("Set BAIOS_DATABASE_URL or supply database_url")
            self.connection = PostgresConnection(self.config)
            self.session = PostgresSession(self.connection)
        elif backend == "memory":
            if not self.config.is_configured():
                self.config = DatabaseConfig("memory://baios")
            self.connection = DatabaseConnection(self.config)
            self.connection.connect()
            self.session = DatabaseSession(self.connection)
        else:
            raise ValueError(f"Unsupported database backend: {backend}")

        self.transaction = TransactionManager(self.session)
        self.unit_of_work = UnitOfWork(self.transaction)

    def get_unit_of_work(self):
        return self.unit_of_work

    def is_ready(self, *, additional_schema_check=None) -> bool:
        if self.backend == "postgresql":
            return self.connection.is_ready(additional_schema_check=additional_schema_check)
        return additional_schema_check is None and self.connection.is_connected()
