from contextlib import contextmanager
from threading import local

from psycopg import connect
from psycopg.rows import dict_row


class PostgresConnection:
    def __init__(self, config):
        self.config = config

    def connect(self, *, autocommit=False):
        return connect(
            self.config.database_url,
            autocommit=autocommit,
            row_factory=dict_row,
        )


class PostgresSession:
    """Use one connection per synchronous unit of work."""

    def __init__(self, connection):
        self.connection = connection
        self._state = local()

    def is_active(self):
        return hasattr(self._state, "connection")

    def begin(self):
        if self.is_active():
            raise RuntimeError("Database session is already active")

        self._state.connection = self.connection.connect()

    def commit(self):
        connection = self._active_connection()
        connection.commit()
        self._close(connection)

    def rollback(self):
        connection = self._active_connection()
        try:
            connection.rollback()
        finally:
            self._close(connection)

    def _close(self, connection):
        del self._state.connection
        connection.close()

    def _active_connection(self):
        if not self.is_active():
            raise RuntimeError("Database session is not active")

        return self._state.connection

    @contextmanager
    def cursor(self):
        if self.is_active():
            with self._state.connection.cursor() as cursor:
                yield cursor
            return

        with self.connection.connect(autocommit=True) as connection:
            with connection.cursor() as cursor:
                yield cursor
