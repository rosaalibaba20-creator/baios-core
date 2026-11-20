import json
import sys

import pytest
from fastapi.testclient import TestClient
from psycopg import OperationalError

from bootstrap.container import Container
from bootstrap.postgres_cli import main as postgres_cli
from infrastructure.database.schemas.postgres_schema import initialize_postgres_schema
from presentation.http_api import create_app


def sandbox_client(container):
    return TestClient(
        create_app(container, read_token="synthetic-read", write_token="synthetic-write")
    )


def test_liveness_and_readiness_do_not_read_business_data(monkeypatch):
    container = Container(backend="memory")

    def unexpected(*_args):
        pytest.fail("A health probe accessed business data or Audit")

    monkeypatch.setattr(container.get_contract_use_case, "execute", unexpected)
    monkeypatch.setattr(container.repository_provider.access_audit_repository, "record", unexpected)
    with sandbox_client(container) as client:
        live = client.get("/health/live")
        ready = client.get("/health/ready")

    assert live.status_code == ready.status_code == 200
    assert live.json() == {"status": "alive"}
    assert ready.json() == {"status": "ready"}


def test_unreachable_postgres_leaves_liveness_up_and_hides_error(monkeypatch, caplog):
    container = Container("postgresql://localhost/synthetic", backend="postgresql")

    def offline(**kwargs):
        assert kwargs["connect_timeout"] == 2
        raise OperationalError("synthetic connection detail")

    monkeypatch.setattr(container.database_provider.connection, "connect", offline)
    with sandbox_client(container) as client:
        live = client.get("/health/live")
        ready = client.get("/health/ready")

    assert live.status_code == 200
    assert live.json() == {"status": "alive"}
    assert ready.status_code == 503
    assert ready.json() == {"status": "not_ready"}
    assert "synthetic connection detail" not in caplog.text


@pytest.mark.postgres
def test_postgres_readiness_requires_migrations_and_tables(empty_postgres_url):
    container = Container(empty_postgres_url)
    session = container.database_provider.session

    with sandbox_client(container) as client:
        assert client.get("/health/ready").status_code == 503
        container.unit_of_work.run(lambda: initialize_postgres_schema(session))
        assert client.get("/health/ready").json() == {"status": "ready"}
        with session.cursor() as cursor:
            cursor.execute("DELETE FROM baios_schema_migrations WHERE version = 4")
        assert client.get("/health/ready").status_code == 503
        with session.cursor() as cursor:
            cursor.execute("INSERT INTO baios_schema_migrations (version) VALUES (4)")
            cursor.execute("DROP TABLE baios_outbox")
        assert client.get("/health/ready").status_code == 503
        assert client.get("/health/live").status_code == 200



def test_cli_readiness_rejects_missing_postgres_url(monkeypatch, capsys):
    monkeypatch.delenv("BAIOS_DATABASE_URL", raising=False)
    monkeypatch.setattr(sys, "argv", ["postgres_cli", "db-readiness"])
    with pytest.raises(SystemExit) as unavailable:
        postgres_cli()
    assert unavailable.value.code == 1
    assert json.loads(capsys.readouterr().out) == {"status": "not_ready"}


@pytest.mark.postgres
def test_cli_readiness_is_read_only_before_and_after_migration(
    empty_postgres_url, monkeypatch, capsys
):
    monkeypatch.setenv("BAIOS_DATABASE_URL", empty_postgres_url)
    monkeypatch.setattr(sys, "argv", ["postgres_cli", "db-readiness"])
    container = Container(empty_postgres_url)
    session = container.database_provider.session

    with pytest.raises(SystemExit) as unavailable:
        postgres_cli()
    assert unavailable.value.code == 1
    assert json.loads(capsys.readouterr().out) == {"status": "not_ready"}
    with session.cursor() as cursor:
        cursor.execute("SELECT to_regclass('baios_schema_migrations') AS ledger")
        assert cursor.fetchone()["ledger"] is None

    container.unit_of_work.run(lambda: initialize_postgres_schema(session))
    postgres_cli()
    assert json.loads(capsys.readouterr().out) == {"status": "ready"}
    with session.cursor() as cursor:
        cursor.execute("SELECT version FROM baios_schema_migrations ORDER BY version")
        assert [row["version"] for row in cursor] == [1, 2, 3, 4]
    assert container.outbox_repository.get_unprocessed() == []


@pytest.mark.postgres
def test_readiness_rejects_missing_audit_column_even_with_current_ledger(postgres_url):
    container = Container(postgres_url)
    with container.database_provider.session.cursor() as cursor:
        cursor.execute("ALTER TABLE baios_access_audit DROP COLUMN http_status")
        cursor.execute("SELECT max(version) AS version FROM baios_schema_migrations")
        assert cursor.fetchone()["version"] == 4

    with sandbox_client(container) as client:
        response = client.get("/health/ready")
        assert response.status_code == 503
        assert response.json() == {"status": "not_ready"}
        assert client.get("/health/live").status_code == 200
