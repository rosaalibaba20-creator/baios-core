import json
import sys

import pytest
from fastapi.testclient import TestClient
from psycopg import OperationalError

from application.commands.create_contract import CreateContractCommand
from bootstrap.container import Container
from bootstrap.postgres_cli import main as postgres_cli
from infrastructure.database.postgres import PostgresConnection
from infrastructure.database.schemas.postgres_schema import initialize_postgres_schema
from infrastructure.tenancy.customer_club import create_tenant_club_schema
from infrastructure.tenancy.postgres import create_tenant_schema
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
        assert [row["version"] for row in cursor] == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
    assert container.outbox_repository.get_unprocessed() == []


@pytest.mark.postgres
@pytest.mark.parametrize(
    "schema_change",
    [
        pytest.param("ALTER TABLE baios_access_audit DROP COLUMN http_status", id="missing-audit-outcome"),
        pytest.param("ALTER TABLE baios_outbox DROP COLUMN request_id", id="missing-outbox-request"),
        pytest.param(
            "ALTER TABLE baios_outbox ALTER COLUMN created_at TYPE timestamp "
            "USING created_at AT TIME ZONE 'UTC'",
            id="outbox-created-at-missing-time-zone",
        ),
        pytest.param(
            "ALTER TABLE baios_outbox ALTER COLUMN processed_at TYPE timestamp "
            "USING processed_at AT TIME ZONE 'UTC'",
            id="outbox-processed-at-missing-time-zone",
        ),
        pytest.param(
            "ALTER TABLE baios_outbox ALTER COLUMN created_at DROP NOT NULL",
            id="outbox-nullable-created-at",
        ),
        pytest.param(
            "ALTER TABLE baios_outbox ALTER COLUMN processed_at SET NOT NULL",
            id="outbox-required-processed-at",
        ),
        pytest.param(
            "ALTER TABLE baios_outbox ALTER COLUMN processed DROP NOT NULL",
            id="outbox-nullable-processed",
        ),
        pytest.param(
            "ALTER TABLE baios_outbox ALTER COLUMN dead_letter DROP NOT NULL",
            id="outbox-nullable-dead-letter",
        ),
        # The pending index predicate also requires booleans. Drop the index only in this isolated fixture.
        pytest.param(
            "DROP INDEX baios_outbox_pending_idx; "
            "ALTER TABLE baios_outbox ALTER COLUMN processed TYPE text USING processed::text",
            id="outbox-processed-type",
        ),
        pytest.param(
            "DROP INDEX baios_outbox_pending_idx; "
            "ALTER TABLE baios_outbox ALTER COLUMN dead_letter TYPE text USING dead_letter::text",
            id="outbox-dead-letter-type",
        ),
        pytest.param("DROP TABLE baios_insurance_policies", id="missing-insurance-policies"),
        pytest.param("DROP TABLE baios_club_consent_evidence", id="missing-consent-evidence"),
        pytest.param("DROP TABLE baios_budget_ledger", id="missing-budget-ledger"),
        pytest.param("ALTER TABLE baios_budget_ledger DROP CONSTRAINT baios_budget_ledger_tenant_id_scope_idempotency_key_key", id="missing-budget-idempotency-key"),
        pytest.param("ALTER TABLE baios_budget_ledger ALTER COLUMN expires_at TYPE timestamp USING expires_at AT TIME ZONE 'UTC'", id="budget-expiry-type"),
        pytest.param("ALTER TABLE baios_budget_ledger ALTER COLUMN status DROP NOT NULL", id="budget-nullable-status"),
        pytest.param("ALTER TABLE baios_club_consent_evidence DROP COLUMN policy_version", id="missing-consent-policy-version"),
        pytest.param(
            "ALTER TABLE baios_insurance_policies DROP CONSTRAINT baios_insurance_policies_pkey",
            id="missing-insurance-policy-key",
        ),
        pytest.param(
            "ALTER TABLE baios_insurance_policies DROP CONSTRAINT baios_insurance_policies_pkey, "
            "ADD PRIMARY KEY (policy_id, end_date)",
            id="composite-insurance-policy-key",
        ),
        pytest.param(
            "ALTER TABLE baios_insurance_policies DROP CONSTRAINT baios_insurance_policies_pkey, "
            "ADD PRIMARY KEY (policy_id) DEFERRABLE INITIALLY IMMEDIATE",
            id="deferrable-insurance-policy-key",
        ),
        pytest.param(
            "ALTER TABLE baios_insurance_policies ALTER COLUMN start_date TYPE timestamp",
            id="insurance-start-date-type",
        ),
        pytest.param(
            "ALTER TABLE baios_insurance_policies ALTER COLUMN end_date TYPE timestamp",
            id="insurance-end-date-type",
        ),
        pytest.param(
            "ALTER TABLE baios_insurance_policies ALTER COLUMN followed_up_at TYPE timestamp "
            "USING followed_up_at AT TIME ZONE 'UTC'",
            id="insurance-follow-up-time-type",
        ),
        pytest.param(
            "ALTER TABLE baios_insurance_policies ALTER COLUMN policy_id TYPE bigint "
            "USING policy_id::bigint",
            id="insurance-policy-id-type",
        ),
        pytest.param(
            "ALTER TABLE baios_insurance_policies ALTER COLUMN followed_up_by TYPE bigint "
            "USING followed_up_by::bigint",
            id="insurance-follow-up-actor-type",
        ),
        pytest.param(
            "ALTER TABLE baios_insurance_policies ALTER COLUMN start_date DROP NOT NULL",
            id="insurance-nullable-start-date",
        ),
        pytest.param(
            "ALTER TABLE baios_insurance_policies ALTER COLUMN end_date DROP NOT NULL",
            id="insurance-nullable-end-date",
        ),
        pytest.param(
            "ALTER TABLE baios_outbox ALTER COLUMN request_id TYPE text USING request_id::text",
            id="outbox-request-type",
        ),
        pytest.param(
            "ALTER TABLE baios_club_members DROP CONSTRAINT baios_club_members_mobile_key",
            id="club-no-mobile-unique-key",
        ),
        pytest.param(
            "ALTER TABLE baios_club_members DROP CONSTRAINT baios_club_members_mobile_key; "
            "ALTER TABLE baios_club_members ADD UNIQUE (mobile) DEFERRABLE",
            id="club-deferrable-mobile-unique-key",
        ),
        pytest.param(
            "ALTER TABLE baios_club_members DROP CONSTRAINT baios_club_members_mobile_key; "
            "CREATE UNIQUE INDEX club_mobile_partial ON baios_club_members (mobile) "
            "WHERE first_name IS NOT NULL",
            id="club-partial-mobile-unique-key",
        ),
        pytest.param(
            "ALTER TABLE baios_club_activities DROP CONSTRAINT baios_club_activities_pkey",
            id="club-no-activity-id-key",
        ),
        pytest.param(
            "ALTER TABLE baios_outbox ALTER COLUMN payload TYPE text USING payload::text",
            id="outbox-payload-type",
        ),
        pytest.param(
            "ALTER TABLE baios_access_audit ALTER COLUMN request_id TYPE text USING request_id::text",
            id="audit-request-type",
        ),
    ],
)
def test_readiness_rejects_incompatible_schema_with_current_ledger(
    postgres_url, schema_change, monkeypatch, capsys
):
    container = Container(postgres_url)
    with container.database_provider.session.cursor() as cursor:
        cursor.execute(schema_change)
        cursor.execute("SELECT max(version) AS version FROM baios_schema_migrations")
        assert cursor.fetchone()["version"] == 10

    with sandbox_client(container) as client:
        response = client.get("/health/ready")
        assert response.status_code == 503
        assert response.json() == {"status": "not_ready"}
        assert client.get("/health/live").status_code == 200

    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)
    monkeypatch.setattr(sys, "argv", ["postgres_cli", "db-readiness"])
    with pytest.raises(SystemExit) as unavailable:
        postgres_cli()
    assert unavailable.value.code == 1
    assert json.loads(capsys.readouterr().out) == {"status": "not_ready"}


@pytest.mark.postgres
def test_readiness_times_out_under_a_table_lock_and_recovers(postgres_url):
    container = Container(postgres_url)
    with sandbox_client(container) as client:
        with container.database_provider.connection.connect() as blocker, blocker.cursor() as cursor:
            # Release the lock eventually even if the readiness timeout regresses.
            cursor.execute("SET LOCAL idle_in_transaction_session_timeout = '10s'")
            cursor.execute("LOCK TABLE baios_contracts IN ACCESS EXCLUSIVE MODE")
            assert client.get("/health/live").status_code == 200
            blocked = client.get("/health/ready")
            assert blocked.status_code == 503
            assert blocked.json() == {"status": "not_ready"}

        recovered = client.get("/health/ready")
        assert recovered.status_code == 200
        assert recovered.json() == {"status": "ready"}


@pytest.mark.postgres
def test_worker_cli_preserves_pending_event_when_postgres_is_unavailable(
    postgres_url, monkeypatch, capsys
):
    worker = Container(postgres_url)
    worker.create_contract_handler.handle(
        CreateContractCommand(
            contract_id="synthetic-worker-recovery",
            customer_id="synthetic-customer",
            title="Worker recovery",
            start_date="2026-11-20",
            end_date="2026-12-20",
        )
    )
    pending, = worker.outbox_repository.get_unprocessed()
    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)
    monkeypatch.setattr(sys, "argv", ["postgres_cli", "process-outbox"])

    def offline(_connection, **_options):
        raise OperationalError("synthetic private connection detail")

    with monkeypatch.context() as outage:
        outage.setattr(PostgresConnection, "connect", offline)
        with pytest.raises(SystemExit) as unavailable:
            postgres_cli()

    assert unavailable.value.code == 1
    failure = capsys.readouterr()
    assert failure.out == ""
    assert failure.err.startswith("Outbox processing failed:")
    assert "synthetic private connection detail" not in failure.err
    assert vars(worker.outbox_repository.get_by_id(pending.message_id)) == vars(pending)
    assert not worker.processed_event_repository.exists(pending.message_id)

    postgres_cli()
    assert "Processed outbox messages: 1" in capsys.readouterr().out
    delivered = worker.outbox_repository.get_by_id(pending.message_id)
    assert delivered.is_processed()
    assert delivered.attempt_count == 1
    assert worker.processed_event_repository.exists(pending.message_id)


@pytest.mark.postgres
def test_tenant_club_readiness_requires_opt_in_schema_without_initializing_it(postgres_url):
    container = Container(postgres_url)
    session = container.database_provider.session
    scoped_app = create_app(
        container, read_token="synthetic-read", write_token="synthetic-write",
        enable_tenant_club=True,
    )
    with sandbox_client(container) as legacy, TestClient(scoped_app) as scoped:
        assert legacy.get("/health/ready").json() == {"status": "ready"}
        unavailable = scoped.get("/health/ready")
        assert unavailable.status_code == 503
        assert unavailable.json() == {"status": "not_ready"}
        assert scoped.get("/health/live").status_code == 200
        with session.cursor() as cursor:
            cursor.execute("SELECT to_regclass('baios_tenant_resources') AS tenant_resources")
            assert cursor.fetchone()["tenant_resources"] is None
        container.unit_of_work.run(lambda: create_tenant_schema(session))
        assert scoped.get("/health/ready").status_code == 503
        assert legacy.get("/health/ready").status_code == 200
        container.unit_of_work.run(lambda: create_tenant_club_schema(session))
        assert scoped.get("/health/ready").json() == {"status": "ready"}
        assert legacy.get("/health/ready").status_code == 200
        with session.cursor() as cursor:
            cursor.execute("ALTER TABLE baios_tenant_outbox ALTER COLUMN request_id TYPE text")
        assert scoped.get("/health/ready").status_code == 503
        assert legacy.get("/health/ready").status_code == 200
