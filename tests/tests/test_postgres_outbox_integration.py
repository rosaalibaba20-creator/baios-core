import os
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import uuid4

import pytest

from application.commands.create_contract import CreateContractCommand
from bootstrap.container import Container
from domains.contracts.events.contract_created import ContractCreated
from infrastructure.database.schemas.postgres_schema import initialize_postgres_schema


@pytest.fixture
def postgres_url():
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
            scoped_url = make_conninfo(url, options=f"-csearch_path={schema}")
            container = Container(scoped_url)
            session = container.database_provider.session
            container.unit_of_work.run(lambda: initialize_postgres_schema(session))
            yield scoped_url
        finally:
            connection.execute(
                sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema))
            )


def command_for(contract_id):
    return CreateContractCommand(
        contract_id=contract_id,
        customer_id="CU-PG",
        title="قرارداد آزمایشی",
        start_date="2026-11-01",
        end_date="2027-11-01",
    )


def test_committed_contract_and_outbox_survive_a_new_container(postgres_url, monkeypatch):
    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)
    writer = Container()
    writer_events = []
    writer.bus.subscribe(ContractCreated, writer_events.append)
    contract = writer.create_contract_handler.handle(command_for("C-PG-PERSIST"))
    assert writer_events == []

    worker = Container()
    stored = worker.contract_repository.get_by_id(contract.id)
    assert stored.title == contract.title
    assert stored.start_date == contract.start_date
    assert stored.created_at == contract.created_at
    message, = worker.outbox_repository.get_unprocessed()
    assert message.payload == {"contract_id": contract.id}

    events = []
    worker.bus.subscribe(ContractCreated, events.append)
    assert worker.outbox_processor.process_pending() == 1
    assert [event.event_id for event in events] == [message.message_id]

    restarted = Container()
    assert restarted.outbox_processor.process_pending() == 0
    stored_message = restarted.outbox_repository.get_by_id(message.message_id)
    assert stored_message.is_processed()
    assert stored_message.attempt_count == 1
    assert restarted.processed_event_repository.exists(message.message_id)


@pytest.mark.parametrize("deferred", [False, True], ids=["write-failure", "commit-failure"])
def test_postgres_rolls_back_contract_and_event(postgres_url, deferred):
    from psycopg import errors, sql

    container = Container(postgres_url)
    session = container.database_provider.session
    mode = (
        sql.SQL("DEFERRABLE INITIALLY DEFERRED") if deferred else sql.SQL("NOT DEFERRABLE")
    )
    with session.cursor() as cursor:
        cursor.execute("CREATE TABLE accepted_event_types (event_type text PRIMARY KEY)")
        cursor.execute(
            sql.SQL(
                """
                ALTER TABLE baios_outbox ADD CONSTRAINT accepted_event_type
                FOREIGN KEY (event_type) REFERENCES accepted_event_types (event_type) {}
                """
            ).format(mode)
        )

    command = command_for("C-PG-ROLLBACK")
    with pytest.raises(errors.ForeignKeyViolation):
        container.create_contract_handler.handle(command)

    reader = Container(postgres_url)
    assert not container.unit_of_work.is_active()
    assert reader.contract_repository.get_by_id(command.contract_id) is None
    assert reader.outbox_repository.get_unprocessed() == []

    with session.cursor() as cursor:
        cursor.execute(
            "INSERT INTO accepted_event_types (event_type) VALUES (%s)",
            ("ContractCreated",),
        )
    assert container.create_contract_handler.handle(command).id == command.contract_id


def test_postgres_retry_and_dead_letter_state_are_durable(postgres_url):
    writer = Container(postgres_url)
    writer.create_contract_handler.handle(command_for("C-PG-RETRY"))
    pending, = writer.outbox_repository.get_unprocessed()
    attempts = []

    def failing_handler(event):
        attempts.append(event.event_id)
        raise RuntimeError("Handler failure")

    for attempt in range(1, pending.max_attempts + 1):
        worker = Container(postgres_url)
        worker.bus.subscribe(ContractCreated, failing_handler)
        assert worker.outbox_processor.process_pending() == 0
        message = worker.outbox_repository.get_by_id(pending.message_id)
        assert message.attempt_count == attempt
        assert message.last_error == "Handler failure"

    restarted = Container(postgres_url)
    dead_letter, = restarted.dead_letter_repository.get_all()
    assert dead_letter.message_id == pending.message_id
    assert dead_letter.is_dead_letter()
    assert restarted.outbox_processor.process_pending() == 0
    assert attempts == [pending.message_id] * pending.max_attempts
    assert not restarted.processed_event_repository.exists(pending.message_id)


def test_postgres_workers_skip_a_message_locked_by_another_worker(postgres_url):
    first = Container(postgres_url)
    first.create_contract_handler.handle(command_for("C-PG-LOCK"))
    pending, = first.outbox_repository.get_unprocessed()
    handling = Event()
    release = Event()

    def slow_handler(event):
        handling.set()
        if not release.wait(10):
            raise TimeoutError("Timed out waiting for the second worker")

    first.bus.subscribe(ContractCreated, slow_handler)
    second = Container(postgres_url)
    second_events = []
    second.bus.subscribe(ContractCreated, second_events.append)

    with ThreadPoolExecutor(max_workers=1) as executor:
        result = executor.submit(first.outbox_processor.process_message, pending.message_id)
        try:
            assert handling.wait(10)
            assert second.outbox_processor.process_message(pending.message_id) is False
        finally:
            release.set()
        assert result.result(timeout=10) is True

    assert second_events == []
    stored = second.outbox_repository.get_by_id(pending.message_id)
    assert stored.is_processed()
    assert stored.attempt_count == 1
