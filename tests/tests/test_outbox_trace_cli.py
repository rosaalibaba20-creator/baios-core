import json
import sys
from uuid import uuid4

import pytest

from application.commands.create_contract import CreateContractCommand
from bootstrap.container import Container
from bootstrap.postgres_cli import main
from domains.contracts.events.contract_created import ContractCreated


@pytest.mark.parametrize(
    "arguments",
    [
        ["outbox-trace"],
        ["outbox-trace", "--request-id", "invalid"],
        ["outbox-status", "--request-id", "00000000-0000-0000-0000-000000000001"],
    ],
)
def test_outbox_trace_requires_a_uuid_and_rejects_misrouted_flags(arguments, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["postgres_cli", *arguments])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2


def create_traceable_event(writer):
    request_id = uuid4()
    writer.create_contract_handler.handle(
        CreateContractCommand(
            "synthetic-trace-contract", "synthetic-trace-customer", "Sandbox trace",
            "2026-11-20", "2026-12-20", request_id=request_id,
        )
    )
    pending, = writer.outbox_repository.get_unprocessed()
    return request_id, pending


def trace(value, monkeypatch, capsys):
    capsys.readouterr()
    monkeypatch.setattr(sys, "argv", ["postgres_cli", "outbox-trace", "--request-id", str(value)])
    main()
    captured = capsys.readouterr()
    assert captured.err == ""
    return json.loads(captured.out)


@pytest.mark.postgres
def test_outbox_trace_reports_retry_and_delivery_without_exposing_details(
    postgres_url, monkeypatch, capsys
):
    writer = Container(postgres_url)
    request_id, pending = create_traceable_event(writer)
    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)
    summary = {"message_id": pending.message_id, "processed": False, "dead_letter": False}
    assert trace(uuid4(), monkeypatch, capsys) == []
    assert trace(request_id, monkeypatch, capsys) == [{**summary, "attempt_count": 0}]

    def fail(_event):
        raise RuntimeError("synthetic private detail")

    writer.bus.subscribe(ContractCreated, fail)
    assert writer.outbox_processor.process_pending() == 0
    assert trace(request_id, monkeypatch, capsys) == [{**summary, "attempt_count": 1}]
    fresh = Container(postgres_url)
    assert fresh.outbox_repository.get_by_id(pending.message_id).last_error == "synthetic private detail"

    assert fresh.outbox_processor.process_pending() == 1
    assert trace(request_id, monkeypatch, capsys) == [
        {**summary, "processed": True, "attempt_count": 2}
    ]


@pytest.mark.postgres
def test_outbox_trace_keeps_the_same_event_through_dead_letter_and_requeue(
    postgres_url, monkeypatch, capsys
):
    writer = Container(postgres_url)
    request_id, event = create_traceable_event(writer)
    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)

    def fail(_event):
        raise RuntimeError("synthetic consumer outage")

    writer.bus.subscribe(ContractCreated, fail)
    for _ in range(event.max_attempts):
        assert writer.outbox_processor.process_pending() == 0
    summary = {"message_id": event.message_id, "processed": False, "attempt_count": event.max_attempts}
    assert trace(request_id, monkeypatch, capsys) == [{**summary, "dead_letter": True}]

    fresh = Container(postgres_url)
    assert fresh.outbox_repository.requeue_dead_letter(event.message_id)
    assert trace(request_id, monkeypatch, capsys) == [{**summary, "dead_letter": False}]
    assert fresh.outbox_processor.process_pending() == 1
    assert trace(request_id, monkeypatch, capsys) == [{
        **summary, "processed": True, "dead_letter": False,
        "attempt_count": event.max_attempts + 1,
    }]
