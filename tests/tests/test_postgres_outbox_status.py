import json
import subprocess
import sys
from datetime import UTC, datetime, timedelta

import pytest

from bootstrap import postgres_cli
from bootstrap.container import Container
from bootstrap.postgres_cli import main
from domains.contracts.events.contract_created import ContractCreated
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
@pytest.mark.parametrize("flag", [
    "--warn-pending-age-seconds", "--warn-dead-letter-count", "--warn-stalled-count",
])
def test_outbox_status_rejects_invalid_warning_option(command, threshold, flag, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["postgres_cli", command, flag, threshold])
    with pytest.raises(SystemExit) as invalid:
        main()
    assert invalid.value.code == 2
    assert flag in capsys.readouterr().err


def run_cli_process(*args):
    return subprocess.run(
        [sys.executable, "-m", "bootstrap.postgres_cli", *args],
        capture_output=True, text=True, check=False, timeout=10,
    )


def test_monitoring_process_detects_backlog_and_clears_after_worker(postgres_url, monkeypatch):
    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)
    event = ContractCreated(
        "synthetic-monitoring-contract", event_id="synthetic-monitoring-event",
        occurred_at=datetime.now(UTC) - timedelta(minutes=10),
    )
    Container(postgres_url).outbox_repository.save(OutboxMessage.from_event(event))
    monitor = ("outbox-status", "--warn-pending-age-seconds", "300")

    warning = run_cli_process(*monitor)
    assert (warning.returncode, warning.stderr) == (3, "")
    assert json.loads(warning.stdout)["pending_age_warning"] is True

    worker = run_cli_process("process-outbox", "--json")
    assert (worker.returncode, worker.stderr) == (0, "")
    assert json.loads(worker.stdout) == {"selected": 1, "delivered": 1, "not_delivered": 0}

    cleared = run_cli_process(*monitor)
    assert (cleared.returncode, cleared.stderr) == (0, "")
    summary = json.loads(cleared.stdout)
    assert summary["pending_age_warning"] is False
    assert summary["oldest_pending_age_seconds"] is None
    assert summary["processed"] == 1


def test_monitoring_process_distinguishes_database_failure(empty_postgres_url, monkeypatch):
    monkeypatch.setenv("BAIOS_DATABASE_URL", empty_postgres_url)
    failed = run_cli_process("outbox-status", "--warn-pending-age-seconds", "300")
    assert (failed.returncode, failed.stdout) == (1, "")
    assert json.loads(failed.stderr) == {"error": "database_operation_failed"}


def test_monitoring_process_times_out_under_a_table_lock_and_recovers(postgres_url, monkeypatch):
    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)
    container = Container(postgres_url)
    message = OutboxMessage("locked-monitoring-event", "example", {})
    container.outbox_repository.save(message)
    monitor = ("outbox-status", "--warn-pending-age-seconds", "300")

    with container.database_provider.connection.connect() as blocker:
        blocker.execute("LOCK TABLE baios_outbox IN ACCESS EXCLUSIVE MODE")
        failed = run_cli_process(*monitor)
        assert (failed.returncode, failed.stdout) == (1, "")
        assert json.loads(failed.stderr) == {"error": "database_operation_failed"}

    recovered = run_cli_process(*monitor)
    assert (recovered.returncode, recovered.stderr) == (0, "")
    assert json.loads(recovered.stdout)["pending"] == 1
    assert vars(container.outbox_repository.get_by_id(message.message_id)) == vars(message)


@pytest.mark.parametrize("category", ["dead_letter", "stalled"])
def test_monitoring_warns_for_terminal_counts_without_pending_messages(
    postgres_url, monkeypatch, category,
):
    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)
    repository = Container(postgres_url).outbox_repository
    monitor = (
        "outbox-status", "--warn-pending-age-seconds", "60",
        "--warn-dead-letter-count", "2", "--warn-stalled-count", "2",
    )
    for index in range(2):
        message = OutboxMessage(f"terminal-{index}", "example", {}, max_attempts=1)
        message.record_attempt()
        if category == "dead_letter":
            message.record_failure("synthetic")
        repository.save(message)
        result = run_cli_process(*monitor)
        assert (result.returncode, result.stderr) == ((0 if index == 0 else 3), "")
        summary = json.loads(result.stdout)
        assert summary[category] == index + 1
        assert summary[f"{category}_warning"] is (index == 1)
        assert summary["pending_age_warning"] is False
        other = "stalled" if category == "dead_letter" else "dead_letter"
        assert summary[f"{other}_warning"] is False
