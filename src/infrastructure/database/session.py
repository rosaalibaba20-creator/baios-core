from infrastructure.database.connection import DatabaseConnection
from infrastructure.database.memory_store import InMemoryStore


class DatabaseSession:
    """In-memory session used by the development backend."""

    def __init__(self, connection: DatabaseConnection):
        self.connection = connection
        self.store = InMemoryStore()

    def begin(self):
        if not self.connection.is_connected():
            raise RuntimeError("Database connection is not active")

        self.store.begin()

    def commit(self):
        self.store.commit()

    def rollback(self):
        self.store.rollback()

    def is_active(self):
        return self.store.is_active()
