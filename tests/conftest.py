import os
from uuid import uuid4

import pytest


@pytest.fixture(autouse=True)
def isolate_application_database_config(monkeypatch):
    monkeypatch.delenv("BAIOS_DATABASE_URL", raising=False)


@pytest.fixture
def empty_postgres_url():
    url = os.getenv("BAIOS_TEST_POSTGRES_URL")
    if not url:
        pytest.skip("set BAIOS_TEST_POSTGRES_URL to run PostgreSQL integration tests")

    import psycopg
    from psycopg import sql
    from psycopg.conninfo import make_conninfo

    schema = f"baios_test_{uuid4().hex}"
    with psycopg.connect(url, autocommit=True) as connection:
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            yield make_conninfo(url, options=f"-csearch_path={schema}")
        finally:
            connection.execute(
                sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema))
            )


@pytest.fixture
def postgres_url(empty_postgres_url):
    from bootstrap.container import Container
    from infrastructure.database.schemas.postgres_schema import initialize_postgres_schema

    container = Container(empty_postgres_url)
    session = container.database_provider.session
    container.unit_of_work.run(lambda: initialize_postgres_schema(session))
    return empty_postgres_url
