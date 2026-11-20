from concurrent.futures import ThreadPoolExecutor
from datetime import date
from queue import Queue
from threading import Barrier, Event
from time import monotonic, sleep
from uuid import uuid4

import pytest

from application.commands.create_contract import CreateContractCommand
from application.use_cases.create_contract import ContractCreationConflict
from bootstrap.container import Container
from domains.contracts.entities.contract import Contract, ContractValidationError
from domains.contracts.events.contract_created import ContractCreated


pytestmark = pytest.mark.postgres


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
    assert [event.occurred_at for event in events] == [message.created_at]

    restarted = Container()
    assert restarted.outbox_processor.process_pending() == 0
    stored_message = restarted.outbox_repository.get_by_id(message.message_id)
    assert stored_message.is_processed()
    assert stored_message.attempt_count == 1
    assert restarted.processed_event_repository.exists(message.message_id)


def test_postgres_read_contract_through_application_after_restart(postgres_url):
    writer = Container(postgres_url)
    command = command_for("C-PG-READ")
    original = writer.get_create_contract_handler().handle(command)
    pending, = writer.outbox_repository.get_unprocessed()

    reader = Container(postgres_url)
    query = reader.get_contract_use_case
    assert vars(query.execute(original.id)) == vars(original)
    assert query.execute("C-PG-UNKNOWN") is None

    remaining, = reader.outbox_repository.get_unprocessed()
    assert remaining.message_id == pending.message_id
    assert remaining.attempt_count == 0


def test_postgres_create_contract_replay_after_processing_returns_original(postgres_url):
    writer = Container(postgres_url)
    command = command_for("C-PG-CREATE-REPLAY")
    original = writer.get_create_contract_handler().handle(command)
    pending, = writer.outbox_repository.get_unprocessed()
    assert writer.outbox_processor.process_pending() == 1

    restarted = Container(postgres_url)
    replay = restarted.get_create_contract_handler().handle(command_for(command.contract_id))

    assert replay.id == original.id
    assert replay.created_at == original.created_at
    assert replay.updated_at == original.updated_at
    assert restarted.outbox_repository.get_unprocessed() == []
    assert restarted.outbox_repository.get_by_id(pending.message_id).is_processed()


@pytest.mark.parametrize(
    ("field", "different_value"),
    [
        ("customer_id", "CU-OTHER"),
        ("title", "Different contract"),
        ("start_date", "2026-11-02"),
        ("end_date", "2027-11-02"),
    ],
)
def test_postgres_created_contract_rejects_conflicting_replay(
    postgres_url, field, different_value
):
    writer = Container(postgres_url)
    command = command_for("C-PG-CREATE-CONFLICT")
    original = writer.get_create_contract_handler().handle(command)
    pending, = writer.outbox_repository.get_unprocessed()
    setattr(command, field, different_value)

    with pytest.raises(ContractCreationConflict, match="different details"):
        writer.get_create_contract_handler().handle(command)

    stored = writer.contract_repository.get_by_id(original.id)
    assert vars(stored) == vars(original)
    remaining, = writer.outbox_repository.get_unprocessed()
    assert remaining.message_id == pending.message_id


def test_postgres_create_contract_recognizes_legacy_row_and_date_input(postgres_url):
    writer = Container(postgres_url)
    command = command_for("C-PG-LEGACY")
    legacy = Contract(command.title, command.start_date, command.end_date, command.customer_id)
    legacy.id = command.contract_id
    writer.contract_repository.save(legacy)
    command.start_date = date.fromisoformat(command.start_date)
    command.end_date = date.fromisoformat(command.end_date)

    replay = writer.get_create_contract_handler().handle(command)

    assert vars(replay) == vars(legacy)
    assert writer.outbox_repository.get_unprocessed() == []


@pytest.mark.parametrize(
    ("field", "invalid", "message"),
    [
        ("title", " \t", "title"),
        ("end_date", "2027-02-30", "end_date"),
        ("end_date", "2026-10-31", "End date"),
    ],
)
def test_postgres_invalid_contract_writes_neither_contract_nor_outbox(
    postgres_url, field, invalid, message
):
    writer = Container(postgres_url)
    command = command_for("C-PG-INVALID")
    setattr(command, field, invalid)

    with pytest.raises(ContractValidationError, match=message):
        writer.get_create_contract_handler().handle(command)

    reader = Container(postgres_url)
    assert reader.contract_repository.get_by_id(command.contract_id) is None
    assert reader.outbox_repository.get_unprocessed() == []
    assert not writer.unit_of_work.is_active()

    valid = command_for(command.contract_id)
    created = writer.get_create_contract_handler().handle(valid)
    assert reader.contract_repository.get_by_id(created.id) is not None
    pending, = reader.outbox_repository.get_unprocessed()
    assert pending.payload == {"contract_id": created.id}


def test_postgres_invalid_replay_leaves_committed_contract_and_outbox_untouched(
    postgres_url, monkeypatch
):
    writer = Container(postgres_url)
    command = command_for("C-PG-INVALID-REPLAY")
    original = writer.create_contract_handler.handle(command)
    pending, = writer.outbox_repository.get_unprocessed()
    command.title = " "

    def unexpected_begin():
        pytest.fail("An invalid replay should be rejected before beginning a transaction")

    with monkeypatch.context() as patches:
        patches.setattr(writer.unit_of_work, "begin", unexpected_begin)
        with pytest.raises(ContractValidationError, match="title"):
            writer.create_contract_handler.handle(command)

    reader = Container(postgres_url)
    assert vars(reader.contract_repository.get_by_id(original.id)) == vars(original)
    message, = reader.outbox_repository.get_unprocessed()
    assert message.message_id == pending.message_id
    assert message.attempt_count == 0


def test_postgres_same_day_contract_can_be_replayed_with_alternate_date_type(postgres_url):
    writer = Container(postgres_url)
    command = command_for("C-PG-SAME-DAY")
    command.start_date = date(2028, 2, 29)
    command.end_date = "2028-02-29"
    original = writer.get_create_contract_handler().handle(command)

    reader = Container(postgres_url)
    command.start_date = "2028-02-29"
    command.end_date = date(2028, 2, 29)
    replay = reader.get_create_contract_handler().handle(command)

    assert replay.created_at == original.created_at
    assert replay.start_date == replay.end_date == "2028-02-29"
    pending, = reader.outbox_repository.get_unprocessed()
    assert pending.payload == {"contract_id": original.id}


def test_postgres_reads_existing_row_that_predates_validation(postgres_url):
    reader = Container(postgres_url)
    with reader.database_provider.session.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO baios_contracts
                (id, customer_id, title, start_date, end_date, created_at, updated_at)
            VALUES (%s, %s, %s, %s, %s, now(), now())
            """,
            ("C-PG-OLD-INVALID", "CU-PG", "", "2026-02-30", "2025-12-31"),
        )

    original = reader.contract_repository.get_by_id("C-PG-OLD-INVALID")

    assert original.id == "C-PG-OLD-INVALID"
    assert original.title == ""
    assert original.start_date == "2026-02-30"
    assert original.end_date == "2025-12-31"
    assert reader.outbox_repository.get_unprocessed() == []


@pytest.mark.parametrize("conflicting", [False, True], ids=["same-payload", "conflict"])
def test_postgres_concurrent_contract_creation_writes_one_event(postgres_url, conflicting):
    first = command_for("C-PG-CONCURRENT-CREATE")
    second = command_for(first.contract_id)
    if conflicting:
        second.title = "Different contract"
    start = Barrier(2)

    def create_contract(command):
        handler = Container(postgres_url).get_create_contract_handler()
        start.wait(timeout=10)
        try:
            return handler.handle(command)
        except ContractCreationConflict as error:
            return error

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(create_contract, command) for command in (first, second)]
        results = [future.result(timeout=10) for future in futures]

    reader = Container(postgres_url)
    stored = reader.contract_repository.get_by_id(first.contract_id)
    accepted = [result for result in results if isinstance(result, Contract)]
    conflicts = [result for result in results if isinstance(result, ContractCreationConflict)]
    assert len(accepted) == (1 if conflicting else 2)
    assert all(vars(contract) == vars(stored) for contract in accepted)
    assert len(conflicts) == int(conflicting)
    assert all("different details" in str(error) for error in conflicts)
    message, = reader.outbox_repository.get_unprocessed()
    assert message.payload == {"contract_id": first.contract_id}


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
    assert container.create_contract_handler.handle(command).id == command.contract_id
    message, = reader.outbox_repository.get_unprocessed()
    assert message.payload == {"contract_id": command.contract_id}


def test_postgres_failed_contract_insert_can_be_retried_without_an_orphan_event(postgres_url):
    from psycopg import errors

    writer = Container(postgres_url)
    with writer.database_provider.session.cursor() as cursor:
        cursor.execute(
            "ALTER TABLE baios_contracts ADD CONSTRAINT allowed_customer "
            "CHECK (customer_id <> 'CU-REJECTED')"
        )
    command = command_for("C-PG-INSERT-FAILURE")
    command.customer_id = "CU-REJECTED"

    with pytest.raises(errors.CheckViolation) as error:
        writer.create_contract_handler.handle(command)
    assert error.value.diag.constraint_name == "allowed_customer"
    assert not writer.database_provider.session.is_active()

    reader = Container(postgres_url)
    assert reader.contract_repository.get_by_id(command.contract_id) is None
    assert reader.outbox_repository.get_unprocessed() == []

    command = command_for(command.contract_id)
    original = writer.create_contract_handler.handle(command)
    replay = reader.create_contract_handler.handle(command)

    assert vars(replay) == vars(original)
    message, = reader.outbox_repository.get_unprocessed()
    assert message.payload == {"contract_id": original.id}


def test_postgres_waiting_create_writes_one_contract_and_event_after_first_commit_fails(
    postgres_url, monkeypatch
):
    from psycopg import errors

    first = Container(postgres_url)
    waiting = Container(postgres_url)
    reader = Container(postgres_url)
    with reader.database_provider.session.cursor() as cursor:
        cursor.execute("CREATE TABLE allowed_customers (id text PRIMARY KEY)")
        cursor.execute("INSERT INTO allowed_customers VALUES ('CU-PG')")
        cursor.execute(
            """
            ALTER TABLE baios_contracts ADD CONSTRAINT allowed_customer
            FOREIGN KEY (customer_id) REFERENCES allowed_customers (id)
            DEFERRABLE INITIALLY DEFERRED
            """
        )

    valid = command_for("C-PG-FAILED-RACE")
    valid.request_id = uuid4()
    rejected = command_for(valid.contract_id)
    rejected.customer_id = "CU-REJECTED"
    rejected.request_id = uuid4()
    ready_to_commit = Event()
    release_commit = Event()
    waiting_pid = Queue()
    commit = first.unit_of_work.transaction.commit
    insert = waiting.contract_repository.insert_if_absent

    def pause_before_commit():
        assert first.contract_repository.get_by_id(rejected.contract_id) is not None
        uncommitted, = first.outbox_repository.get_unprocessed()
        assert uncommitted.request_id == rejected.request_id
        ready_to_commit.set()
        assert release_commit.wait(timeout=10)
        commit()

    def record_waiting_pid(contract):
        with waiting.database_provider.session.cursor() as cursor:
            cursor.execute("SELECT pg_backend_pid() AS pid")
            waiting_pid.put(cursor.fetchone()["pid"])
        return insert(contract)

    monkeypatch.setattr(first.unit_of_work.transaction, "commit", pause_before_commit)
    monkeypatch.setattr(waiting.contract_repository, "insert_if_absent", record_waiting_pid)

    with ThreadPoolExecutor(max_workers=2) as executor:
        rejected_run = executor.submit(first.create_contract_handler.handle, rejected)
        try:
            assert ready_to_commit.wait(timeout=10)
            assert reader.contract_repository.get_by_id(valid.contract_id) is None
            assert reader.outbox_repository.get_unprocessed() == []
            waiting_run = executor.submit(waiting.create_contract_handler.handle, valid)
            pid = waiting_pid.get(timeout=5)
            with reader.database_provider.session.cursor() as cursor:
                deadline = monotonic() + 5
                while monotonic() < deadline:
                    cursor.execute(
                        "SELECT cardinality(pg_blocking_pids(%s)) > 0 AS blocked", (pid,)
                    )
                    if cursor.fetchone()["blocked"]:
                        break
                    sleep(0.02)
                else:
                    pytest.fail("The competing insert did not wait on the first transaction")
        finally:
            release_commit.set()
        with pytest.raises(errors.ForeignKeyViolation) as error:
            rejected_run.result(timeout=10)
        assert error.value.diag.constraint_name == "allowed_customer"
        created = waiting_run.result(timeout=10)

    assert created.customer == valid.customer_id
    assert vars(reader.contract_repository.get_by_id(valid.contract_id)) == vars(created)
    replay = command_for(valid.contract_id)
    replay.request_id = uuid4()
    assert vars(reader.create_contract_handler.handle(replay)) == vars(created)
    message, = reader.outbox_repository.get_unprocessed()
    assert message.payload == {"contract_id": created.id}
    assert message.request_id == valid.request_id
    assert reader.outbox_repository.trace_request(rejected.request_id) == []
    assert reader.outbox_repository.trace_request(replay.request_id) == []


def test_postgres_processing_commit_failure_rolls_back_handler_and_delivery_state(postgres_url):
    from psycopg import errors

    worker = Container(postgres_url)
    contract = worker.create_contract_handler.handle(command_for("C-PG-DELIVERY-COMMIT"))
    pending, = worker.outbox_repository.get_unprocessed()
    session = worker.database_provider.session
    with session.cursor() as cursor:
        cursor.execute("CREATE TABLE approved_handler_events (event_id text PRIMARY KEY)")
        cursor.execute(
            """
            CREATE TABLE handler_writes (
                event_id text PRIMARY KEY REFERENCES approved_handler_events (event_id)
                DEFERRABLE INITIALLY DEFERRED
            )
            """
        )

    def write_in_handler(event):
        with session.cursor() as cursor:
            cursor.execute("INSERT INTO handler_writes VALUES (%s)", (event.event_id,))

    worker.bus.subscribe(ContractCreated, write_in_handler)
    with pytest.raises(errors.ForeignKeyViolation):
        worker.outbox_processor.process_message(pending.message_id)
    assert not session.is_active()

    reader = Container(postgres_url)
    assert vars(reader.contract_repository.get_by_id(contract.id)) == vars(contract)
    message, = reader.outbox_repository.get_unprocessed()
    assert message.message_id == pending.message_id
    assert message.attempt_count == 0
    assert message.processed_at is None
    assert not reader.processed_event_repository.exists(pending.message_id)
    with reader.database_provider.session.cursor() as cursor:
        cursor.execute("SELECT event_id FROM handler_writes")
        assert cursor.fetchall() == []
        cursor.execute(
            "INSERT INTO approved_handler_events VALUES (%s)", (pending.message_id,)
        )

    assert worker.outbox_processor.process_message(pending.message_id) is True
    assert worker.outbox_processor.process_message(pending.message_id) is False
    message = reader.outbox_repository.get_by_id(pending.message_id)
    assert message.is_processed()
    assert message.attempt_count == 1
    assert reader.processed_event_repository.exists(pending.message_id)
    with reader.database_provider.session.cursor() as cursor:
        cursor.execute("SELECT event_id FROM handler_writes")
        assert cursor.fetchall() == [{"event_id": pending.message_id}]


@pytest.mark.parametrize("requeue", [False, True], ids=["automatic-retry", "dead-letter-requeue"])
def test_postgres_retry_reuses_id_after_independent_effect_commits(
    postgres_url, monkeypatch, requeue
):
    worker = Container(postgres_url)
    contract = worker.create_contract_handler.handle(command_for("C-PG-INDEPENDENT-EFFECT"))
    pending, = worker.outbox_repository.get_unprocessed()
    session = worker.database_provider.session
    provider_connection = session.connection
    with provider_connection.connect(autocommit=True) as provider:
        provider.execute(
            "CREATE TABLE synthetic_effect_receipts (event_id text PRIMARY KEY, contract_id text)"
        )

    attempted = []
    applied = []

    def perform_effect(event):
        attempted.append(event.event_id)
        # Model a provider whose receipt is committed outside the worker transaction.
        with provider_connection.connect(autocommit=True) as provider:
            receipt = provider.execute(
                """
                INSERT INTO synthetic_effect_receipts (event_id, contract_id)
                VALUES (%s, %s)
                ON CONFLICT (event_id) DO NOTHING
                RETURNING event_id
                """,
                (event.event_id, event.contract_id),
            ).fetchone()
        if receipt is not None:
            applied.append(receipt["event_id"])

    def fail_to_record_delivery(_event_id):
        with session.cursor() as cursor:
            cursor.execute("SELECT 1 / 0")

    monkeypatch.setattr(worker.processed_event_repository, "mark_processed", fail_to_record_delivery)
    worker.bus.subscribe(ContractCreated, perform_effect)
    failed_attempts = pending.max_attempts if requeue else 1
    for _ in range(failed_attempts):
        assert worker.outbox_processor.process_pending() == 0

    restarted = Container(postgres_url)
    retry = restarted.outbox_repository.get_by_id(pending.message_id)
    assert retry.attempt_count == failed_attempts
    assert retry.processed_at is None
    assert not restarted.processed_event_repository.exists(pending.message_id)
    assert attempted == [pending.message_id] * failed_attempts
    assert applied == [pending.message_id]

    restarted.bus.subscribe(ContractCreated, perform_effect)
    if requeue:
        assert retry.is_dead_letter()
        assert restarted.outbox_processor.process_pending() == 0
        assert restarted.outbox_repository.requeue_dead_letter(pending.message_id)
    assert restarted.outbox_processor.process_pending() == 1
    assert restarted.outbox_processor.process_pending() == 0
    delivered = restarted.outbox_repository.get_by_id(pending.message_id)
    assert delivered.attempt_count == failed_attempts + 1
    assert delivered.is_processed()
    assert restarted.processed_event_repository.exists(pending.message_id)
    assert attempted == [pending.message_id] * (failed_attempts + 1)
    assert applied == [pending.message_id]
    with provider_connection.connect() as provider:
        assert provider.execute("SELECT * FROM synthetic_effect_receipts").fetchall() == [
            {"event_id": pending.message_id, "contract_id": contract.id}
        ]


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


def test_postgres_sql_handler_failure_rolls_back_and_retries_same_message(postgres_url):
    worker = Container(postgres_url)
    worker.create_contract_handler.handle(command_for("C-PG-SQL-RETRY"))
    pending, = worker.outbox_repository.get_unprocessed()
    session = worker.database_provider.session
    with session.cursor() as cursor:
        cursor.execute("CREATE TABLE handler_writes (event_id text PRIMARY KEY)")

    attempts = []

    def intermittently_failing_handler(event):
        attempts.append(event.event_id)
        with session.cursor() as cursor:
            cursor.execute("INSERT INTO handler_writes VALUES (%s)", (event.event_id,))
            if len(attempts) == 1:
                cursor.execute("SELECT 1 / 0")

    worker.bus.subscribe(ContractCreated, intermittently_failing_handler)
    assert worker.outbox_processor.process_message(pending.message_id) is False
    assert not worker.unit_of_work.is_active()
    assert not session.is_active()

    reader = Container(postgres_url)
    failed, = reader.outbox_repository.get_unprocessed()
    assert failed.message_id == pending.message_id
    assert failed.attempt_count == 1
    assert "division by zero" in failed.last_error
    assert not reader.processed_event_repository.exists(pending.message_id)
    with reader.database_provider.session.cursor() as cursor:
        cursor.execute("SELECT event_id FROM handler_writes")
        assert cursor.fetchall() == []

    assert worker.outbox_processor.process_message(pending.message_id) is True
    stored = reader.outbox_repository.get_by_id(pending.message_id)
    assert stored.is_processed()
    assert stored.attempt_count == 2
    assert stored.last_error is None
    assert reader.processed_event_repository.exists(pending.message_id)
    assert worker.outbox_processor.process_message(pending.message_id) is False
    assert attempts == [pending.message_id, pending.message_id]
    with reader.database_provider.session.cursor() as cursor:
        cursor.execute("SELECT event_id FROM handler_writes")
        assert cursor.fetchall() == [{"event_id": pending.message_id}]


def test_postgres_permanent_sql_handler_failure_reaches_dead_letter(postgres_url):
    writer = Container(postgres_url)
    writer.create_contract_handler.handle(command_for("C-PG-SQL-DEAD"))
    pending, = writer.outbox_repository.get_unprocessed()
    attempts = []

    for attempt in range(1, pending.max_attempts + 1):
        worker = Container(postgres_url)

        def failing_handler(event):
            attempts.append(event.event_id)
            with worker.database_provider.session.cursor() as cursor:
                cursor.execute("SELECT 1 / 0")

        worker.bus.subscribe(ContractCreated, failing_handler)
        assert worker.outbox_processor.process_pending() == 0
        reader = Container(postgres_url)
        stored = reader.outbox_repository.get_by_id(pending.message_id)
        assert stored.attempt_count == attempt
        assert stored.is_dead_letter() is (attempt == pending.max_attempts)

    dead_letter, = reader.dead_letter_repository.get_all()
    assert dead_letter.message_id == pending.message_id
    assert reader.outbox_repository.get_pending_ids() == []
    assert worker.outbox_processor.process_message(pending.message_id) is False
    assert attempts == [pending.message_id] * pending.max_attempts
    assert not reader.processed_event_repository.exists(pending.message_id)


@pytest.mark.parametrize("deferred", [False, True], ids=["write-failure", "commit-failure"])
def test_postgres_reports_retry_persistence_failure_without_losing_message(
    postgres_url, deferred
):
    from psycopg import errors, sql

    worker = Container(postgres_url)
    worker.create_contract_handler.handle(command_for("C-PG-RETRY-STATE"))
    pending, = worker.outbox_repository.get_unprocessed()
    session = worker.database_provider.session

    def failing_handler(event):
        with session.cursor() as cursor:
            cursor.execute("SELECT 1 / 0")

    worker.bus.subscribe(ContractCreated, failing_handler)
    mode = (
        sql.SQL("DEFERRABLE INITIALLY DEFERRED") if deferred else sql.SQL("NOT DEFERRABLE")
    )
    with session.cursor() as cursor:
        cursor.execute("CREATE TABLE allowed_attempt_counts (value integer PRIMARY KEY)")
        cursor.execute("INSERT INTO allowed_attempt_counts VALUES (0)")
        cursor.execute(
            sql.SQL(
                """
                ALTER TABLE baios_outbox ADD CONSTRAINT allowed_attempt_count
                FOREIGN KEY (attempt_count) REFERENCES allowed_attempt_counts (value) {}
                """
            ).format(mode)
        )

    with pytest.raises(errors.ForeignKeyViolation) as exc_info:
        worker.outbox_processor.process_message(pending.message_id)

    assert any(
        "retry state" in note and pending.message_id in note
        for note in exc_info.value.__notes__
    )
    assert not worker.unit_of_work.is_active()
    assert not session.is_active()
    reader = Container(postgres_url)
    message, = reader.outbox_repository.get_unprocessed()
    assert message.message_id == pending.message_id
    assert message.can_retry()
    assert message.attempt_count == 0
    assert not reader.processed_event_repository.exists(pending.message_id)

    with session.cursor() as cursor:
        cursor.execute("INSERT INTO allowed_attempt_counts VALUES (1)")
    assert worker.outbox_processor.process_message(pending.message_id) is False
    assert reader.outbox_repository.get_by_id(pending.message_id).attempt_count == 1


def test_postgres_workers_skip_message_between_rollback_and_retry_record(
    postgres_url, monkeypatch
):
    first = Container(postgres_url)
    first.create_contract_handler.handle(command_for("C-PG-LOCK-RETRY"))
    pending, = first.outbox_repository.get_unprocessed()
    session = first.database_provider.session
    rolled_back = Event()
    release = Event()
    run = first.unit_of_work.run

    def failing_handler(event):
        with session.cursor() as cursor:
            cursor.execute("SELECT 1 / 0")

    def pause_after_rollback(operation):
        try:
            return run(operation)
        except Exception:
            assert not session.is_active()
            rolled_back.set()
            if not release.wait(10):
                raise TimeoutError("Timed out waiting for the second worker")
            raise

    first.bus.subscribe(ContractCreated, failing_handler)
    monkeypatch.setattr(first.unit_of_work, "run", pause_after_rollback)
    second = Container(postgres_url)
    second_events = []
    second.bus.subscribe(ContractCreated, second_events.append)

    with ThreadPoolExecutor(max_workers=1) as executor:
        result = executor.submit(first.outbox_processor.process_message, pending.message_id)
        try:
            assert rolled_back.wait(10)
            assert second.outbox_repository.get_by_id(pending.message_id).attempt_count == 0
            assert second.outbox_processor.process_message(pending.message_id) is False
        finally:
            release.set()
        assert result.result(timeout=10) is False

    assert second_events == []
    stored = second.outbox_repository.get_by_id(pending.message_id)
    assert stored.attempt_count == 1
    assert not stored.is_processed()
    assert second.outbox_processor.process_message(pending.message_id) is True
    assert [event.event_id for event in second_events] == [pending.message_id]
