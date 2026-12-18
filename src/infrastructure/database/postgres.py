from contextlib import contextmanager
from threading import local

from psycopg import Error, connect
from psycopg.rows import dict_row

from infrastructure.database.schemas.postgres_schema import postgres_schema_is_ready


class PostgresConnection:
    def __init__(self, config):
        self.config = config

    def connect(self, *, autocommit=False, **options):
        return connect(
            self.config.database_url,
            autocommit=autocommit,
            row_factory=dict_row,
            **options,
        )

    @contextmanager
    def probe_cursor(self):
        with self.connect(connect_timeout=2) as connection, connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION READ ONLY")
            cursor.execute("SET LOCAL statement_timeout = '2s'")
            yield cursor

    def is_ready(self, *, additional_schema_check=None) -> bool:
        try:
            with self.probe_cursor() as cursor:
                if not postgres_schema_is_ready(cursor):
                    return False
                return additional_schema_check is None or additional_schema_check(cursor)
        except Error:
            return False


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
