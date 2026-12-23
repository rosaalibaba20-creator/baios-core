import json
import sys

import pytest
from psycopg import OperationalError

from bootstrap.container import Container
from bootstrap.postgres_cli import main
from infrastructure.database.postgres import PostgresConnection


@pytest.mark.parametrize(
    "arguments",
    [
        ["init-db"],
        ["outbox-status"],
        ["outbox-dead-letters"],
        ["outbox-trace", "--request-id", "00000000-0000-0000-0000-000000000001"],
        ["outbox-requeue", "--message-id", "synthetic-event"],
    ],
)
def test_operational_cli_hides_postgres_connection_errors(arguments, monkeypatch, capsys):
    monkeypatch.setenv("BAIOS_DATABASE_URL", "postgresql://localhost/synthetic")
    monkeypatch.setattr(sys, "argv", ["postgres_cli", *arguments])

    def unavailable(_connection, **_options):
        raise OperationalError("synthetic connection detail")

    monkeypatch.setattr(PostgresConnection, "connect", unavailable)
    with pytest.raises(SystemExit) as failure:
        main()

    assert failure.value.code == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert json.loads(output.err) == {"error": "database_unavailable"}


def test_operational_cli_reports_missing_configuration(monkeypatch, capsys):
    monkeypatch.delenv("BAIOS_DATABASE_URL", raising=False)
    monkeypatch.setattr(sys, "argv", ["postgres_cli", "outbox-status"])
    with pytest.raises(SystemExit) as failure:
        main()

    assert failure.value.code == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert json.loads(output.err) == {"error": "database_not_configured"}


@pytest.mark.postgres
@pytest.mark.parametrize(
    "arguments",
    [
        ["outbox-status"],
        ["outbox-trace", "--request-id", "00000000-0000-0000-0000-000000000001"],
    ],
)
def test_operational_cli_reports_schema_errors_without_raw_details(
    arguments, empty_postgres_url, monkeypatch, capsys
):
    monkeypatch.setenv("BAIOS_DATABASE_URL", empty_postgres_url)
    monkeypatch.setattr(sys, "argv", ["postgres_cli", *arguments])
    with pytest.raises(SystemExit) as failure:
        main()
    assert failure.value.code == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert json.loads(output.err) == {"error": "database_operation_failed"}

    container = Container(empty_postgres_url)
    with container.database_provider.session.cursor() as cursor:
        cursor.execute("SELECT to_regclass('baios_schema_migrations') AS ledger")
        assert cursor.fetchone()["ledger"] is None


@pytest.mark.parametrize(
    "arguments",
    [
        ["outbox-trace", "--request-id", "00000000-0000-0000-0000-000000000000"],
        ["audit-trace", "--request-id", "00000000-0000-0000-0000-000000000000"],
        ["process-outbox", "--batch", "5"],
        ["outbox-status", "--inc"],
    ],
)
def test_operational_cli_rejects_zero_request_id_and_abbreviated_flags(arguments, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["postgres_cli", *arguments])
    with pytest.raises(SystemExit) as failure:
        main()
    assert failure.value.code == 2
