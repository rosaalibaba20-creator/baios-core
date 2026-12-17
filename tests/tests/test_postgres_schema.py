import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from psycopg.errors import DivisionByZero
from psycopg.types.json import Jsonb

from bootstrap.container import Container
from bootstrap.postgres_cli import main as postgres_cli
from domains.contracts.entities.contract import Contract
from domains.contracts.events.contract_created import ContractCreated
from infrastructure.database.schemas import postgres_schema
from infrastructure.outbox.outbox_message import OutboxMessage
from infrastructure.security.access_audit_repository import AccessDecision
from presentation.http_api import create_app


pytestmark = pytest.mark.postgres


def migrate(url):
    container = Container(url)
    session = container.database_provider.session
    container.unit_of_work.run(lambda: postgres_schema.initialize_postgres_schema(session))


def applied_migrations(container):
    with container.database_provider.session.cursor() as cursor:
        cursor.execute("SELECT version, applied_at FROM baios_schema_migrations ORDER BY version")
        return cursor.fetchall()


def test_empty_schema_is_versioned_and_can_be_migrated_twice(empty_postgres_url):
    migrate(empty_postgres_url)
    container = Container(empty_postgres_url)
    first = applied_migrations(container)

    assert [row["version"] for row in first] == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
    assert all(row["applied_at"] is not None for row in first)
    assert container.contract_repository.get_by_id("MISSING") is None

    migrate(empty_postgres_url)

    assert applied_migrations(container) == first


@pytest.mark.parametrize("version", [0, 4, 5, 6], ids=["unversioned", "version-four", "version-five", "version-six"])
def test_migration_adopts_legacy_schema_with_existing_data(empty_postgres_url, monkeypatch, version):
    before = Container(empty_postgres_url)
    if version:
        with monkeypatch.context() as patch:
            patch.setattr(postgres_schema, "_MIGRATIONS", postgres_schema._MIGRATIONS[:version])
            migrate(empty_postgres_url)
    else:
        with before.database_provider.session.cursor() as cursor:
            for statement in postgres_schema.STATEMENTS:
                cursor.execute(statement)
    contract = Contract("قرارداد آزمایشی", "2026-01-01", "2027-01-01", "CU-TEST")
    contract.id = "C-EXISTING"
    before.contract_repository.save(contract)
    pending = OutboxMessage(str(uuid4()), ContractCreated.event_type, {"contract_id": contract.id})
    with before.database_provider.session.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO baios_outbox
                (message_id, event_type, payload, created_at, processed,
                 attempt_count, max_attempts, dead_letter)
            VALUES (%s, %s, %s, %s, false, 0, %s, false)
            """,
            (
                pending.message_id, pending.event_type, Jsonb(pending.payload),
                pending.created_at, pending.max_attempts,
            ),
        )

    monkeypatch.delenv("BAIOS_SANDBOX_IDENTITIES", raising=False)
    app = create_app(before, read_token="synthetic-reader", write_token="synthetic-writer")
    with TestClient(app) as client:
        response = client.get("/health/ready")
        assert response.status_code == 503
        assert response.json() == {"status": "not_ready"}

        monkeypatch.setenv("BAIOS_DATABASE_URL", empty_postgres_url)
        monkeypatch.setattr(sys, "argv", ["postgres_cli", "init-db"])
        postgres_cli()

        response = client.get("/health/ready")
        assert response.status_code == 200
        assert response.json() == {"status": "ready"}

    after = Container(empty_postgres_url)
    assert [row["version"] for row in applied_migrations(after)] == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
    assert vars(after.contract_repository.get_by_id(contract.id)) == vars(contract)
    still_pending, = after.outbox_repository.get_unprocessed()
    assert vars(still_pending) == vars(pending)


def test_failed_migration_rolls_back_ddl_and_version_history(empty_postgres_url, monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(
            postgres_schema,
            "_MIGRATIONS",
            postgres_schema._MIGRATIONS + ((11, ("SELECT 1 / 0",)),),
        )
        with pytest.raises(DivisionByZero):
            migrate(empty_postgres_url)

    container = Container(empty_postgres_url)
    with container.database_provider.session.cursor() as cursor:
        cursor.execute(
            "SELECT to_regclass('baios_contracts') AS contracts, "
            "to_regclass('baios_schema_migrations') AS migrations"
        )
        assert cursor.fetchone() == {"contracts": None, "migrations": None}

    migrate(empty_postgres_url)
    assert [row["version"] for row in applied_migrations(container)] == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]


def test_two_migration_runners_record_one_version(empty_postgres_url):
    ready = Barrier(2)

    def migrate_together():
        ready.wait(timeout=5)
        migrate(empty_postgres_url)

    with ThreadPoolExecutor(max_workers=2) as pool:
        pending = [pool.submit(migrate_together) for _ in range(2)]
        for result in pending:
            result.result(timeout=10)

    container = Container(empty_postgres_url)
    assert [row["version"] for row in applied_migrations(container)] == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]


def test_v2_migration_upgrades_a_versioned_database(empty_postgres_url, monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(postgres_schema, "_MIGRATIONS", postgres_schema._MIGRATIONS[:1])
        migrate(empty_postgres_url)

    container = Container(empty_postgres_url)
    baseline, = applied_migrations(container)
    assert baseline["version"] == 1

    migrate(empty_postgres_url)

    migrations = applied_migrations(container)
    assert migrations[0] == baseline
    # Verify the full ordered history explicitly, including the new ledger.
    assert [row["version"] for row in migrations] == list(range(1, 11))
    with container.database_provider.session.cursor() as cursor:
        cursor.execute("SELECT to_regclass('baios_budget_ledger') AS ledger")
        assert cursor.fetchone()["ledger"] == "baios_budget_ledger"


def test_v3_migration_preserves_legacy_audit_rows(empty_postgres_url, monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(postgres_schema, "_MIGRATIONS", postgres_schema._MIGRATIONS[:2])
        migrate(empty_postgres_url)

    record = AccessDecision(uuid4(), "read", "reader", "allowed", datetime.now(UTC))
    before = Container(empty_postgres_url)
    baseline = applied_migrations(before)
    with before.database_provider.session.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO baios_access_audit (request_id, action, actor_role, decision, occurred_at)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (record.request_id, record.action, record.actor_role, record.decision, record.occurred_at),
        )

    migrate(empty_postgres_url)
    after = Container(empty_postgres_url)
    assert applied_migrations(after)[:2] == baseline
    assert after.repository_provider.access_audit_repository.get_by_request_id(record.request_id) == record
