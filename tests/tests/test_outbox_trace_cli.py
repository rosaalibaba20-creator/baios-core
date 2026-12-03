import json
import subprocess
import sys
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from application.commands.create_contract import CreateContractCommand
from bootstrap.container import Container
from bootstrap.postgres_cli import main
from domains.contracts.events.contract_created import ContractCreated
from infrastructure.outbox.outbox_message import OutboxMessage
from infrastructure.outbox.postgres_outbox_repository import PostgresDeadLetterRepository
from infrastructure.security.access_audit_repository import PostgresAccessAuditRepository
from presentation.http_api import create_app


@pytest.mark.parametrize(
    "arguments",
    [
        ["outbox-trace"],
        ["audit-trace"],
        ["audit-trace", "--request-id", "invalid"],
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


@pytest.mark.postgres
def test_outbox_trace_times_out_under_a_table_lock_and_recovers(postgres_url, monkeypatch):
    writer = Container(postgres_url)
    request_id, pending = create_traceable_event(writer)
    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)
    command = [sys.executable, "-m", "bootstrap.postgres_cli", "outbox-trace",
               "--request-id", str(request_id)]

    def run_trace():
        return subprocess.run(command, capture_output=True, text=True, timeout=10, check=False)

    with writer.database_provider.connection.connect() as blocker:
        blocker.execute("LOCK TABLE baios_outbox IN ACCESS EXCLUSIVE MODE")
        failed = run_trace()
        assert (failed.returncode, failed.stdout) == (1, "")
        assert json.loads(failed.stderr) == {"error": "database_operation_failed"}

    recovered = run_trace()
    assert (recovered.returncode, recovered.stderr) == (0, "")
    assert json.loads(recovered.stdout) == [{
        "message_id": pending.message_id, "processed": False,
        "dead_letter": False, "attempt_count": 0,
    }]
    assert vars(writer.outbox_repository.get_by_id(pending.message_id)) == vars(pending)


@pytest.mark.parametrize("active", [False, True])
def test_audit_trace_uses_bounded_cursor_only_outside_unit_of_work(active):
    session = MagicMock()
    session.is_active.return_value = active
    selected = session.cursor if active else session.connection.probe_cursor
    skipped = session.connection.probe_cursor if active else session.cursor
    cursor = selected.return_value.__enter__.return_value
    cursor.fetchone.return_value = None
    skipped.return_value.__enter__.return_value.fetchone.return_value = None
    request_id = uuid4()

    assert PostgresAccessAuditRepository(session).get_by_request_id(request_id) is None
    selected.assert_called_once_with()
    skipped.assert_not_called()
    cursor.execute.assert_called_once()
    assert cursor.execute.call_args.args[1] == (request_id,)


@pytest.mark.postgres
def test_audit_trace_times_out_under_a_table_lock_and_recovers(postgres_url, monkeypatch):
    writer = Container(postgres_url)
    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)
    monkeypatch.delenv("BAIOS_SANDBOX_IDENTITIES", raising=False)
    with TestClient(create_app(writer, read_token="synthetic-reader", write_token="synthetic-writer")) as client:
        response = client.get(
            "/v1/contracts", params={"contract_id": "missing-synthetic-contract"},
            headers={"Authorization": "Bearer synthetic-reader"},
        )
    assert response.status_code == 404
    request_id = UUID(response.headers["X-Request-ID"])
    audit = writer.repository_provider.access_audit_repository
    original = audit.get_by_request_id(request_id)
    command = [sys.executable, "-m", "bootstrap.postgres_cli", "audit-trace",
               "--request-id", str(request_id)]

    with writer.database_provider.connection.connect() as blocker:
        blocker.execute("LOCK TABLE baios_access_audit IN ACCESS EXCLUSIVE MODE")
        failed = subprocess.run(command, capture_output=True, text=True, timeout=10, check=False)
        assert (failed.returncode, failed.stdout) == (1, "")
        assert json.loads(failed.stderr) == {"error": "database_operation_failed"}

    recovered = subprocess.run(command, capture_output=True, text=True, timeout=10, check=False)
    assert (recovered.returncode, recovered.stderr) == (0, "")
    assert json.loads(recovered.stdout) == {"action": "read", "decision": "allowed", "http_status": 404}
    assert audit.get_by_request_id(request_id) == original


@pytest.mark.postgres
def test_audit_trace_summarizes_http_decisions_without_identity(
    postgres_url, monkeypatch, capsys
):
    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)
    monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES", json.dumps([
        {"id": "synthetic-operator", "kind": "user", "role": "writer", "token": "test-writer"},
    ]))
    with TestClient(create_app(Container(postgres_url))) as client:
        denied = client.get("/v1/contracts?contract_id=synthetic")
        missing = client.get(
            "/v1/contracts?contract_id=synthetic",
            headers={"Authorization": "Bearer test-writer"},
        )

    assert denied.status_code == 401
    assert missing.status_code == 404
    capsys.readouterr()
    for request_id, expected in (
        (denied.headers["X-Request-ID"], {
            "action": "read", "decision": "unauthenticated", "http_status": None,
        }),
        (missing.headers["X-Request-ID"], {
            "action": "read", "decision": "allowed", "http_status": 404,
        }),
        (str(uuid4()), None),
    ):
        monkeypatch.setattr(sys, "argv", ["postgres_cli", "audit-trace", "--request-id", request_id])
        main()
        captured = capsys.readouterr()
        assert captured.err == ""
        assert json.loads(captured.out) == expected


@pytest.mark.parametrize("active", [False, True])
def test_dead_letter_page_preserves_transaction_cursor_when_active(active):
    outbox = MagicMock()
    session = outbox.session
    session.is_active.return_value = active
    selected = session.cursor if active else session.connection.probe_cursor
    other = session.connection.probe_cursor if active else session.cursor
    cursor = selected.return_value.__enter__.return_value
    cursor.fetchall.return_value = []

    assert PostgresDeadLetterRepository(outbox).list_summaries(limit=2, offset=4) == []
    selected.assert_called_once_with()
    other.assert_not_called()
    assert cursor.execute.call_args.args[1] == (2, 4)


@pytest.mark.postgres
def test_dead_letter_page_fails_on_table_lock_and_recovers(postgres_url, monkeypatch):
    writer = Container(postgres_url)
    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)
    dead = OutboxMessage(str(uuid4()), "synthetic", {"synthetic": "redacted"}, max_attempts=1)
    dead.record_attempt()
    dead.record_failure("synthetic failure")
    writer.outbox_repository.save(dead)

    command = [sys.executable, "-m", "bootstrap.postgres_cli",
               "outbox-dead-letters", "--limit", "1"]

    def run_page():
        return subprocess.run(command, capture_output=True, text=True, timeout=10, check=False)

    with writer.database_provider.connection.connect() as blocker:
        blocker.execute("LOCK TABLE baios_outbox IN ACCESS EXCLUSIVE MODE")
        failed = run_page()
        assert (failed.returncode, failed.stdout) == (1, "")
        assert json.loads(failed.stderr) == {"error": "database_operation_failed"}

    recovered = run_page()
    assert (recovered.returncode, recovered.stderr) == (0, "")
    assert json.loads(recovered.stdout) == [{
        "message_id": dead.message_id,
        "created_at": dead.created_at.isoformat(),
        "attempt_count": 1,
        "max_attempts": 1,
    }]
    assert vars(writer.outbox_repository.get_by_id(dead.message_id)) == vars(dead)
