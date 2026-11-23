import json
import sys
from datetime import UTC, datetime, timedelta

import pytest

from bootstrap import postgres_cli
from bootstrap.container import Container
from bootstrap.postgres_cli import main
from infrastructure.outbox.outbox_message import OutboxMessage


pytestmark = pytest.mark.postgres


def run_status_cli(url, monkeypatch, capsys, *flags):
    monkeypatch.setenv("BAIOS_DATABASE_URL", url)
    monkeypatch.setattr(sys, "argv", ["postgres_cli", "outbox-status", *flags])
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


def test_outbox_status_can_report_oldest_pending_timestamp(postgres_url, monkeypatch, capsys):
    repository = Container(postgres_url).outbox_repository
    oldest = datetime(2026, 11, 22, 12, tzinfo=UTC)
    assert run_status_cli(
        postgres_url, monkeypatch, capsys, "--include-oldest",
    )["oldest_pending_at"] is None

    for name in ("processed", "dead_letter", "stalled"):
        excluded = OutboxMessage(name, "example", {}, created_at=oldest - timedelta(days=1))
        if name == "processed":
            excluded.mark_as_processed()
        elif name == "dead_letter":
            excluded.attempt_count = excluded.max_attempts
            excluded.record_failure("synthetic failure")
        else:
            excluded.attempt_count = excluded.max_attempts
        repository.save(excluded)

    retry = OutboxMessage("retry", "example", {}, created_at=oldest)
    retry.record_attempt()
    retry.record_failure("synthetic failure")
    repository.save(retry)
    repository.save(OutboxMessage(
        "pending", "example", {}, created_at=oldest + timedelta(hours=1),
    ))
    assert run_status_cli(postgres_url, monkeypatch, capsys, "--include-oldest") == {
        "pending": 1, "retry": 1, "processed": 1, "dead_letter": 1, "stalled": 1,
        "oldest_pending_at": oldest.isoformat(),
    }


def test_outbox_oldest_flag_requires_status(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["postgres_cli", "db-readiness", "--include-oldest"])
    with pytest.raises(SystemExit) as invalid:
        main()
    assert invalid.value.code == 2


def test_outbox_status_alerts_at_pending_age_threshold(postgres_url, monkeypatch, capsys):
    now = datetime(2026, 11, 23, 12, tzinfo=UTC)

    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz):
            return now.astimezone(tz)

    monkeypatch.setattr(postgres_cli, "datetime", FixedDateTime)
    flags = ("--warn-pending-age-seconds", "60")
    empty = run_status_cli(postgres_url, monkeypatch, capsys, *flags)
    assert empty["oldest_pending_age_seconds"] is None
    assert empty["pending_age_warning"] is False

    repository = Container(postgres_url).outbox_repository
    repository.save(OutboxMessage("new", "example", {}, created_at=now - timedelta(seconds=59)))
    fresh = run_status_cli(postgres_url, monkeypatch, capsys, *flags)
    assert fresh["oldest_pending_age_seconds"] == 59
    assert fresh["pending_age_warning"] is False

    boundary = now - timedelta(seconds=60)
    retry = OutboxMessage("retry", "example", {}, created_at=boundary)
    retry.record_attempt()
    repository.save(retry)
    with pytest.raises(SystemExit) as warning:
        run_status_cli(postgres_url, monkeypatch, capsys, *flags)
    assert warning.value.code == 3
    captured = capsys.readouterr()
    assert captured.err == ""
    assert json.loads(captured.out) == {
        "pending": 1, "retry": 1, "processed": 0, "dead_letter": 0, "stalled": 0,
        "oldest_pending_at": boundary.isoformat(),
        "oldest_pending_age_seconds": 60, "pending_age_warning": True,
    }


@pytest.mark.parametrize("command, threshold", [("outbox-status", "0"), ("db-readiness", "60")])
def test_outbox_status_rejects_invalid_pending_age_option(command, threshold, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["postgres_cli", command, "--warn-pending-age-seconds", threshold])
    with pytest.raises(SystemExit) as invalid:
        main()
    assert invalid.value.code == 2
    assert "--warn-pending-age-seconds" in capsys.readouterr().err
