import sys

import pytest

from application.commands.create_contract import CreateContractCommand
from bootstrap.container import Container
from bootstrap.postgres_cli import main


@pytest.mark.parametrize(
    "arguments", [["process-outbox", "--batch-size", "0"], ["outbox-status", "--batch-size", "1"]]
)
def test_worker_cli_rejects_invalid_batch_arguments(arguments, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["postgres_cli", *arguments])
    with pytest.raises(SystemExit) as invalid:
        main()
    assert invalid.value.code == 2


@pytest.mark.postgres
def test_worker_cli_limits_selection_and_leaves_remaining_events_pending(
    postgres_url, monkeypatch, capsys
):
    worker = Container(postgres_url)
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
