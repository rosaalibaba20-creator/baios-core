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


@pytest.mark.postgres
def test_outbox_trace_reports_retry_and_delivery_without_exposing_details(
    postgres_url, monkeypatch, capsys
):
    writer = Container(postgres_url)
    request_id = uuid4()
    writer.create_contract_handler.handle(
        CreateContractCommand(
            "synthetic-trace-contract", "synthetic-trace-customer", "Sandbox trace",
            "2026-11-20", "2026-12-20", request_id=request_id,
        )
    )
    pending, = writer.outbox_repository.get_unprocessed()
    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)

    def trace(value):
        capsys.readouterr()
        monkeypatch.setattr(sys, "argv", ["postgres_cli", "outbox-trace", "--request-id", str(value)])
        main()
        captured = capsys.readouterr()
        assert captured.err == ""
        return json.loads(captured.out)

    summary = {"message_id": pending.message_id, "processed": False, "dead_letter": False}
    assert trace(uuid4()) == []
    assert trace(request_id) == [{**summary, "attempt_count": 0}]

    def fail(_event):
        raise RuntimeError("synthetic private detail")

    writer.bus.subscribe(ContractCreated, fail)
    assert writer.outbox_processor.process_pending() == 0
    assert trace(request_id) == [{**summary, "attempt_count": 1}]
    fresh = Container(postgres_url)
    assert fresh.outbox_repository.get_by_id(pending.message_id).last_error == "synthetic private detail"

    assert fresh.outbox_processor.process_pending() == 1
    assert trace(request_id) == [{**summary, "processed": True, "attempt_count": 2}]
