import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Event

import pytest

from application.commands.create_contract import CreateContractCommand
from bootstrap.container import Container
from bootstrap.postgres_cli import main
from domains.contracts.events.contract_created import ContractCreated
from infrastructure.outbox.outbox_message import OutboxMessage


@pytest.mark.parametrize(
    "arguments",
    [
        ["process-outbox", "--batch-size", "0"],
        ["outbox-status", "--batch-size", "1"],
        ["outbox-status", "--json"],
    ],
)
def test_worker_cli_rejects_invalid_batch_arguments(arguments, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["postgres_cli", *arguments])
    with pytest.raises(SystemExit) as invalid:
        main()
    assert invalid.value.code == 2


def create_batch(worker):
    for number in range(3):
        worker.create_contract_handler.handle(
            CreateContractCommand(
                contract_id=f"synthetic-batch-{number}",
                customer_id="synthetic-customer",
                title="Worker batch",
                start_date="2026-11-20",
                end_date="2026-12-20",
            )
        )


@pytest.mark.postgres
def test_worker_cli_limits_selection_and_leaves_remaining_events_pending(
    postgres_url, monkeypatch, capsys
):
    worker = Container(postgres_url)
    create_batch(worker)
    outbox = worker.outbox_repository
    first, second, remaining = outbox.get_pending_ids()
    assert outbox.get_pending_ids(limit=2) == [first, second]
    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)
    monkeypatch.setattr(sys, "argv", ["postgres_cli", "process-outbox", "--batch-size", "2"])
    main()
    assert "Processed outbox messages: 2" in capsys.readouterr().out
    assert outbox.get_pending_ids() == [remaining]
    assert outbox.get_by_id(remaining).attempt_count == 0
    assert worker.processed_event_repository.get_all() == {first, second}

    monkeypatch.setattr(sys, "argv", ["postgres_cli", "process-outbox"])
    main()
    assert "Processed outbox messages: 1" in capsys.readouterr().out
    assert outbox.get_pending_ids() == []
    assert worker.processed_event_repository.get_all() == {first, second, remaining}


@pytest.mark.postgres
def test_worker_keeps_an_invalid_attempt_count_stalled(postgres_url, monkeypatch, capsys):
    worker = Container(postgres_url)
    outbox = worker.outbox_repository
    now = datetime.now(UTC)
    stalled = OutboxMessage.from_event(ContractCreated(
        "synthetic-stalled-contract", event_id="synthetic-stalled-event",
        occurred_at=now - timedelta(minutes=1),
    ))
    stalled.attempt_count = -1
    outbox.save(stalled)
    pending = OutboxMessage.from_event(ContractCreated(
        "synthetic-pending-contract", event_id="synthetic-pending-event", occurred_at=now,
    ))
    outbox.save(pending)

    assert outbox.get_status_counts()["stalled"] == 1
    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)
    monkeypatch.setattr(sys, "argv", [
        "postgres_cli", "process-outbox", "--batch-size", "1", "--json",
    ])
    main()
    assert json.loads(capsys.readouterr().out) == {
        "selected": 1, "delivered": 1, "not_delivered": 0,
    }
    assert worker.processed_event_repository.get_all() == {pending.message_id}
    assert worker.outbox_processor.process_message(stalled.message_id) is False
    assert vars(outbox.get_by_id(stalled.message_id)) == vars(stalled)
    assert outbox.get_status_counts()["stalled"] == 1


@pytest.mark.postgres
@pytest.mark.parametrize("processed", [False, True])
def test_worker_quarantines_inconsistent_delivery_timestamp(
    postgres_url, monkeypatch, capsys, processed
):
    worker = Container(postgres_url)
    outbox = worker.outbox_repository
    now = datetime.now(UTC)
    inconsistent = OutboxMessage.from_event(ContractCreated(
        "synthetic-inconsistent-contract", event_id="synthetic-inconsistent-event",
        occurred_at=now - timedelta(minutes=1),
    ))
    inconsistent.processed = processed
    inconsistent.processed_at = None if processed else now
    healthy = OutboxMessage.from_event(ContractCreated(
        "synthetic-healthy-contract", event_id="synthetic-healthy-event", occurred_at=now,
    ))
    outbox.save(inconsistent)
    outbox.save(healthy)

    counts, oldest = outbox.get_status_summary()
    assert counts["stalled"] == 1
    assert counts["pending"] == 1
    assert oldest == healthy.created_at
    assert outbox.get_pending_ids(limit=1) == [healthy.message_id]
    assert worker.outbox_processor.process_message(inconsistent.message_id) is False

    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)
    monkeypatch.setattr(sys, "argv", [
        "postgres_cli", "process-outbox", "--batch-size", "1", "--json",
    ])
    main()
    assert json.loads(capsys.readouterr().out) == {
        "selected": 1, "delivered": 1, "not_delivered": 0,
    }
    assert worker.processed_event_repository.get_all() == {healthy.message_id}
    assert vars(outbox.get_by_id(inconsistent.message_id)) == vars(inconsistent)
    assert outbox.get_status_counts()["stalled"] == 1


@pytest.mark.postgres
def test_concurrent_limited_workers_resume_queue_after_locked_event(postgres_url):
    first_worker = Container(postgres_url)
    second_worker = Container(postgres_url)
    create_batch(first_worker)
    outbox = second_worker.outbox_repository
    first, second, third = outbox.get_pending_ids()
    entered, release = Event(), Event()
    delivered = []

    def hold_first(event):
        assert event.event_id == first
        entered.set()
        if not release.wait(timeout=10):
            raise TimeoutError("Timed out waiting to release the first worker")
        delivered.append(event.event_id)

    first_worker.bus.subscribe(ContractCreated, hold_first)
    second_worker.bus.subscribe(ContractCreated, lambda event: delivered.append(event.event_id))
    with ThreadPoolExecutor(max_workers=1) as executor:
        active = executor.submit(first_worker.outbox_processor.process_pending, limit=1)
        try:
            assert entered.wait(timeout=10)
            assert second_worker.outbox_processor.process_pending(limit=2) == 1
            assert delivered == [second]
            assert outbox.get_pending_ids() == [first, third]
            assert outbox.get_by_id(first).attempt_count == 0
            assert outbox.get_by_id(third).attempt_count == 0
        finally:
            release.set()
        assert active.result(timeout=10) == 1

    assert second_worker.outbox_processor.process_pending(limit=1) == 1
    assert delivered == [second, first, third]
    assert outbox.get_pending_ids() == []
    assert second_worker.processed_event_repository.get_all() == {first, second, third}
    assert all(outbox.get_by_id(event_id).attempt_count == 1 for event_id in delivered)


@pytest.mark.postgres
def test_limited_worker_skips_a_row_locked_outside_worker(postgres_url):
    worker = Container(postgres_url)
    create_batch(worker)
    outbox = worker.outbox_repository
    first, second, third = outbox.get_pending_ids()
    emitted = []
    worker.bus.subscribe(ContractCreated, lambda event: emitted.append(event.event_id))

    with ThreadPoolExecutor(max_workers=1) as executor:
        with worker.database_provider.session.connection.connect() as external:
            row = external.execute(
                "SELECT message_id FROM baios_outbox WHERE message_id = %s FOR UPDATE",
                (first,),
            ).fetchone()
            assert row == {"message_id": first}

            batch = executor.submit(worker.outbox_processor.process_pending, limit=2)
            assert batch.result(timeout=10) == 1
            assert emitted == [second]
            assert outbox.get_pending_ids() == [first, third]
            assert outbox.get_by_id(first).attempt_count == 0

    assert worker.outbox_processor.process_pending(limit=2) == 2
    assert emitted == [second, first, third]
    assert outbox.get_pending_ids() == []
    assert worker.processed_event_repository.get_all() == {first, second, third}
    assert all(outbox.get_by_id(event_id).attempt_count == 1 for event_id in emitted)


@pytest.mark.postgres
@pytest.mark.parametrize(
    ("consumer_error", "stored_error"),
    [
        ("synthetic batch consumer failure", "synthetic batch consumer failure"),
        ("synthetic consumer\x00failure", "synthetic consumer\\0failure"),
    ],
)
def test_limited_worker_retries_failed_event_only_in_a_later_batch(
    postgres_url, consumer_error, stored_error
):
    worker = Container(postgres_url)
    create_batch(worker)
    outbox = worker.outbox_repository
    first, second, third = outbox.get_pending_ids()
    attempted = []

    def fail_on_first_delivery(event):
        attempted.append(event.event_id)
        if attempted == [first]:
            raise RuntimeError(consumer_error)

    worker.bus.subscribe(ContractCreated, fail_on_first_delivery)
    assert worker.outbox_processor.process_pending(limit=2) == 1
    assert attempted == [first, second]
    assert outbox.get_pending_ids() == [first, third]
    failed = outbox.get_by_id(first)
    assert failed.attempt_count == 1
    assert failed.processed_at is None
    assert failed.last_error == stored_error
    assert outbox.get_by_id(third).attempt_count == 0
    assert worker.processed_event_repository.get_all() == {second}

    assert worker.outbox_processor.process_pending(limit=2) == 2
    assert attempted == [first, second, first, third]
    assert outbox.get_pending_ids() == []
    assert outbox.get_by_id(first).attempt_count == 2
    assert worker.processed_event_repository.get_all() == {first, second, third}


@pytest.mark.postgres
def test_worker_json_distinguishes_selection_from_delivery(postgres_url, monkeypatch, capsys):
    worker = Container(postgres_url)
    create_batch(worker)
    outbox = worker.outbox_repository
    first, second, third = outbox.get_pending_ids()
    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)
    monkeypatch.setattr(
        sys, "argv", ["postgres_cli", "process-outbox", "--batch-size", "2", "--json"]
    )
    with outbox.processing_lock(first) as acquired:
        assert acquired
        main()
        assert json.loads(capsys.readouterr().out) == {
            "selected": 2, "delivered": 1, "not_delivered": 1,
        }
    assert worker.processed_event_repository.get_all() == {second}
    assert outbox.get_pending_ids() == [first, third]

    main()
    assert json.loads(capsys.readouterr().out) == {
        "selected": 2, "delivered": 2, "not_delivered": 0,
    }
    assert outbox.get_pending_ids() == []

    main()
    assert json.loads(capsys.readouterr().out) == {
        "selected": 0, "delivered": 0, "not_delivered": 0,
    }


@pytest.mark.postgres
def test_worker_json_counts_a_retry_without_printing_its_error(postgres_url, monkeypatch, capsys):
    worker = Container(postgres_url)
    create_batch(worker)
    outbox = worker.outbox_repository
    first, second, third = outbox.get_pending_ids()

    def fail_first(event):
        if event.event_id == first:
            raise RuntimeError("synthetic private consumer detail")

    worker.bus.subscribe(ContractCreated, fail_first)
    monkeypatch.setattr("bootstrap.postgres_cli.Container", lambda **_options: worker)
    monkeypatch.setattr(
        sys, "argv", ["postgres_cli", "process-outbox", "--batch-size", "2", "--json"]
    )
    main()
    output = capsys.readouterr()
    assert json.loads(output.out) == {"selected": 2, "delivered": 1, "not_delivered": 1}
    assert "synthetic private consumer detail" not in output.err
    assert outbox.get_pending_ids() == [first, third]
    failed = outbox.get_by_id(first)
    assert failed.attempt_count == 1
    assert failed.last_error == "synthetic private consumer detail"
    assert outbox.get_by_id(third).attempt_count == 0
    assert worker.processed_event_repository.get_all() == {second}
