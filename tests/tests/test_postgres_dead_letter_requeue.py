import json
import sys
from datetime import UTC, datetime

import pytest
from psycopg import OperationalError

from application.commands.create_contract import CreateContractCommand
from bootstrap.container import Container
from bootstrap.postgres_cli import main
from domains.contracts.events.contract_created import ContractCreated
from infrastructure.database.postgres import PostgresConnection
from infrastructure.outbox.outbox_message import OutboxMessage


def test_requeue_requires_an_explicit_message_id(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["postgres_cli", "outbox-requeue"])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2


def exhaust_message(worker, contract_id):
    worker.create_contract_handler.handle(
        CreateContractCommand(
            contract_id=contract_id,
            customer_id="synthetic-customer",
            title="Sandbox requeue test",
            start_date="2026-11-20",
            end_date="2026-12-20",
        )
    )
    message, = worker.outbox_repository.get_unprocessed()

    def fail(_event):
        raise RuntimeError("synthetic delivery failure")

    worker.bus.subscribe(ContractCreated, fail)
    for _ in range(message.max_attempts):
        assert worker.outbox_processor.process_pending() == 0
    return worker.outbox_repository.get_by_id(message.message_id)


@pytest.mark.postgres
def test_requeue_preserves_identity_and_adds_one_attempt(postgres_url, monkeypatch, capsys):
    original = exhaust_message(Container(postgres_url), "C-REQUEUE")
    assert original.is_dead_letter()
    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)
    monkeypatch.setattr(
        sys, "argv", ["postgres_cli", "outbox-requeue", "--message-id", original.message_id]
    )
    main()
    assert json.loads(capsys.readouterr().out) == {"requeued": True}

    worker = Container(postgres_url)
    current = worker.outbox_repository.get_by_id(original.message_id)
    assert vars(current) == {
        **vars(original),
        "dead_letter": False,
        "max_attempts": original.attempt_count + 1,
    }
    with pytest.raises(SystemExit) as repeated:
        main()
    assert repeated.value.code == 1
    assert json.loads(capsys.readouterr().out) == {"requeued": False}

    delivered = []
    worker.bus.subscribe(ContractCreated, delivered.append)
    assert worker.outbox_processor.process_pending() == 1
    assert worker.outbox_processor.process_pending() == 0
    event, = delivered
    assert (event.event_id, event.occurred_at) == (original.message_id, original.created_at)
    assert worker.processed_event_repository.exists(original.message_id)
    assert not worker.outbox_repository.requeue_dead_letter(original.message_id)


@pytest.mark.postgres
def test_requeue_skips_locked_missing_and_already_delivered_events(postgres_url):
    worker = Container(postgres_url)
    original = exhaust_message(worker, "C-REQUEUE-GUARD")
    repo = worker.outbox_repository
    contender = Container(postgres_url).outbox_repository
    with repo.processing_lock(original.message_id) as acquired:
        assert acquired
        assert not contender.requeue_dead_letter(original.message_id)
    assert not contender.requeue_dead_letter("missing")
    worker.processed_event_repository.mark_processed(original.message_id)
    assert not contender.requeue_dead_letter(original.message_id)
    assert vars(contender.get_by_id(original.message_id)) == vars(original)


@pytest.mark.postgres
def test_requeue_cli_preserves_dead_letter_on_connection_loss(postgres_url, monkeypatch, capsys):
    worker = Container(postgres_url)
    original = exhaust_message(worker, "C-REQUEUE-OUTAGE")
    assert original.is_dead_letter()
    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)
    monkeypatch.setattr(
        sys, "argv", ["postgres_cli", "outbox-requeue", "--message-id", original.message_id]
    )

    def offline(_connection, **_options):
        raise OperationalError("synthetic connection detail")

    with monkeypatch.context() as outage:
        outage.setattr(PostgresConnection, "connect", offline)
        with pytest.raises(SystemExit) as unavailable:
            main()
    assert unavailable.value.code == 1
    failure = capsys.readouterr()
    assert failure.out == ""
    assert json.loads(failure.err) == {"error": "database_unavailable"}
    repository = Container(postgres_url).outbox_repository
    assert vars(repository.get_by_id(original.message_id)) == vars(original)

    main()
    assert json.loads(capsys.readouterr().out) == {"requeued": True}
    current = repository.get_by_id(original.message_id)
    assert vars(current) == {
        **vars(original),
        "dead_letter": False,
        "max_attempts": original.attempt_count + 1,
    }


@pytest.mark.postgres
def test_failed_requeue_attempt_returns_to_dead_letter(postgres_url):
    worker = Container(postgres_url)
    original = exhaust_message(worker, "C-REQUEUE-FAIL")
    repository = worker.outbox_repository
    assert repository.requeue_dead_letter(original.message_id)
    assert worker.outbox_processor.process_pending() == 0
    assert worker.outbox_processor.process_pending() == 0
    failed = repository.get_by_id(original.message_id)
    assert failed.is_dead_letter()
    assert failed.attempt_count == failed.max_attempts == original.attempt_count + 1
    assert not worker.processed_event_repository.exists(original.message_id)


@pytest.mark.parametrize("options", [["--limit", "0"], ["--offset", "-1"]])
def test_dead_letter_listing_rejects_invalid_page(monkeypatch, options):
    monkeypatch.setattr(sys, "argv", ["postgres_cli", "outbox-dead-letters", *options])
    with pytest.raises(SystemExit) as invalid:
        main()
    assert invalid.value.code == 2


@pytest.mark.postgres
def test_dead_letter_listing_pages_without_payload_or_error(postgres_url, monkeypatch, capsys):
    worker = Container(postgres_url)
    repo = worker.outbox_repository
    timestamp = datetime(2026, 11, 20, tzinfo=UTC)
    messages = [
        OutboxMessage(key, "synthetic", {"private": "payload"}, created_at=timestamp)
        for key in (
            "second", "ignored-active", "first", "a-processed", "a-timestamp", "a-both",
            "a-negative-attempts", "a-premature-dead-letter",
        )
    ]
    for message in messages:
        if message.message_id != "ignored-active":
            message.attempt_count = message.max_attempts
            message.record_failure("private error text")
        if message.message_id in ("a-processed", "a-both"):
            message.processed = True
        if message.message_id in ("a-timestamp", "a-both"):
            message.processed_at = timestamp
        if message.message_id == "a-negative-attempts":
            message.attempt_count = -1
        if message.message_id == "a-premature-dead-letter":
            message.attempt_count = message.max_attempts - 1
        repo.save(message)

    counts = repo.get_status_counts()
    assert counts["dead_letter"] == 2
    assert counts["stalled"] == 5
    for event_id in ("a-negative-attempts", "a-premature-dead-letter"):
        assert not repo.requeue_dead_letter(event_id)
    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)
    for offset, event_id in ((0, "first"), (1, "second")):
        monkeypatch.setattr(
            sys,
            "argv",
            ["postgres_cli", "outbox-dead-letters", "--limit", "1", "--offset", str(offset)],
        )
        main()
        assert json.loads(capsys.readouterr().out) == [{
            "message_id": event_id,
            "created_at": timestamp.isoformat(),
            "attempt_count": 3,
            "max_attempts": 3,
        }]
    monkeypatch.setattr(sys, "argv", ["postgres_cli", "outbox-dead-letters", "--limit", "1", "--offset", "2"])
    main()
    assert json.loads(capsys.readouterr().out) == []
    for message in messages:
        assert vars(repo.get_by_id(message.message_id)) == vars(message)
