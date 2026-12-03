import csv
import json
import sys
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from bootstrap.container import Container
from bootstrap.postgres_cli import main
from domains.import_events import SyntheticImportRecorded
from domains.import_preview import PROFILES
from infrastructure.synthetic_import_file import commit_file, preview_file
from infrastructure.synthetic_import_store import SyntheticImportStore


@pytest.mark.postgres
def test_delivery_outage_dead_letter_and_recovery_preserve_verified_ledger(
    postgres_url, tmp_path, monkeypatch, capsys,
):
    core = Container(postgres_url)
    ledger = SyntheticImportStore(core, uuid4())
    run = core.unit_of_work.run
    run(ledger.init)
    # A valid synthetic business batch exercises the real worker and ledger.
    source = tmp_path / "synthetic.csv"
    with source.open("w", encoding="utf8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(PROFILES["C"][0])
        writer.writerow(["INV-1", "SYN-C1", "2026-06-01", "SALE", "", 100, 5, 95, 60])
    _, receipt = preview_file(source, "C")
    batch = uuid4()
    assert run(lambda: commit_file(ledger, batch, source, "C", receipt["approval_digest"]))
    message, = core.outbox_repository.get_unprocessed()
    with core.database_provider.session.cursor() as cursor:
        cursor.execute(
            "UPDATE baios_outbox SET max_attempts = 2, created_at = %s WHERE message_id = %s",
            (datetime.now(UTC) - timedelta(seconds=120), message.message_id),
        )
    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)

    def cli(args, exit_code=None):
        monkeypatch.setattr(sys, "argv", ["postgres_cli", *args])
        if exit_code is None:
            main()
        else:
            with pytest.raises(SystemExit) as stopped:
                main()
            assert stopped.value.code == exit_code
        output = capsys.readouterr()
        assert not output.err
        return json.loads(output.out)

    age = cli(["outbox-status", "--warn-pending-age-seconds", "60"], 3)
    assert age["pending_age_warning"] is True and age["pending"] == 1

    available = False
    deliveries = []
    def consumer(event):
        ledger.consume(event)
        if not available:
            raise ConnectionError("synthetic service unavailable after projection write")
        deliveries.append(event.event_id)

    core.bus.subscribe(SyntheticImportRecorded, consumer)
    assert core.outbox_processor.process_pending(limit=1) == 0
    assert run(ledger.counts) == (1, 1, 0)  # Consumer write was rolled back.
    assert core.outbox_repository.get_status_counts()["retry"] == 1
    assert not core.processed_event_repository.exists(message.message_id)
    assert core.outbox_processor.process_pending(limit=1) == 0
    assert run(ledger.counts) == (1, 1, 0)
    dead = cli(["outbox-status", "--warn-dead-letter-count", "1"], 3)
    assert dead["dead_letter_warning"] is True and dead["dead_letter"] == 1
    page = cli(["outbox-dead-letters", "--limit", "1"])
    assert len(page) == 1 and page[0]["message_id"] == message.message_id
    assert page[0]["attempt_count"] == page[0]["max_attempts"] == 2
    assert core.outbox_processor.process_pending(limit=1) == 0

    available = True
    assert cli(["outbox-requeue", "--message-id", message.message_id]) == {"requeued": True}
    assert cli(["outbox-requeue", "--message-id", message.message_id], 1) == {"requeued": False}
    assert core.outbox_processor.process_pending(limit=1) == 1
    assert core.outbox_processor.process_pending(limit=1) == 0
    assert run(ledger.counts) == (1, 1, 1)
    assert deliveries == [message.message_id]
    assert core.processed_event_repository.exists(message.message_id)
    saved = core.outbox_repository.get_by_id(message.message_id)
    assert (saved.processed, saved.dead_letter, saved.attempt_count) == (True, False, 3)
    recovered = cli(["outbox-status", "--warn-pending-age-seconds", "60", "--warn-dead-letter-count", "1"])
    assert not recovered["pending_age_warning"] and not recovered["dead_letter_warning"]
