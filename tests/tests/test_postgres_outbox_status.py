import json
import sys

import pytest

from bootstrap.container import Container
from bootstrap.postgres_cli import main
from infrastructure.outbox.outbox_message import OutboxMessage


pytestmark = pytest.mark.postgres


def run_status_cli(url, monkeypatch, capsys):
    monkeypatch.setenv("BAIOS_DATABASE_URL", url)
    monkeypatch.setattr(sys, "argv", ["postgres_cli", "outbox-status"])
    main()
    return json.loads(capsys.readouterr().out)


def test_outbox_status_returns_zero_counts_for_an_empty_outbox(postgres_url, monkeypatch, capsys):
    assert run_status_cli(postgres_url, monkeypatch, capsys) == {
        "pending": 0,
        "retry": 0,
        "processed": 0,
        "dead_letter": 0,
        "stalled": 0,
    }


def test_outbox_status_reports_counts_without_exposing_messages(postgres_url, monkeypatch, capsys):
    repository = Container(postgres_url).outbox_repository
    messages = {
        key: OutboxMessage(key, "example", {"detail": "private"}, max_attempts=2)
        for key in ("pending", "retry", "processed", "dead_letter", "stalled")
    }
    messages["retry"].record_attempt()
    messages["retry"].record_failure("private failure")
    messages["processed"].record_attempt()
    messages["processed"].mark_as_processed()
    messages["dead_letter"].attempt_count = 2
    messages["dead_letter"].record_failure("private failure")
    messages["stalled"].attempt_count = 2

    for message in messages.values():
        repository.save(message)

    assert run_status_cli(postgres_url, monkeypatch, capsys) == dict.fromkeys(messages, 1)
    for key, message in messages.items():
        assert vars(repository.get_by_id(key)) == vars(message)
