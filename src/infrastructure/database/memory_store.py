from contextlib import contextmanager
from threading import RLock, local


class InMemoryStore:
    """Share one transaction between repositories in the development backend."""

    def __init__(self):
        self._tables = {}
        self._transaction = local()
        self._lock = RLock()

    def is_active(self):
        return hasattr(self._transaction, "tables")

    def begin(self):
        if self.is_active():
            raise RuntimeError("Database session is already active")

        self._lock.acquire()
        try:
            self._transaction.tables = {
                name: table.copy() for name, table in self._tables.items()
            }
        except BaseException:
            self._lock.release()
            raise

    def commit(self):
        if not self.is_active():
            raise RuntimeError("Database session is not active")

        self._tables = self._transaction.tables
        self._finish()

    def rollback(self):
        if not self.is_active():
            raise RuntimeError("Database session is not active")

        self._finish()

    def _finish(self):
        del self._transaction.tables
        self._lock.release()

    @contextmanager
    def table(self, name):
        with self._lock:
            tables = getattr(self._transaction, "tables", self._tables)
            yield tables.setdefault(name, {})
