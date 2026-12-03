import csv
import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4
from xml.sax.saxutils import escape
from zipfile import ZipFile

import pytest

from bootstrap.container import Container
from domains.import_events import SyntheticImportRecorded
from domains.import_preview import PROFILES
from infrastructure import outcome_store
from infrastructure.in08_governed_handoff import initialize_handoff, integrate_synthetic_batch
from infrastructure.outcome_identity_gateway import OutcomeIdentityGateway
from infrastructure.synthetic_import_file import commit_file, preview_file
from infrastructure.synthetic_import_store import SyntheticImportStore
from presentation.sandbox_identity import configured_identities


def make_file(tmp_path, extension, anchor):
    stamp = anchor.date().isoformat()
    rows = [
        PROFILES["C"][0],
        ["INV-1", "SYN-C1", stamp, "SALE", "", 110, 10, 100, 60],
        ["INV-2", "SYN-C2", stamp, "SALE", "", 80, 0, 80, 40],
        ["REF-1", "SYN-C1", stamp, "REFUND", "INV-1", 20, 0, 20, 10],
    ]
    path = tmp_path / f"synthetic.{extension}"
    if extension == "csv":
        with path.open("w", encoding="utf8", newline="") as f:
            csv.writer(f).writerows(rows)
    else:
        body = []
        for i, row in enumerate(rows, 1):
            cells = [
                f'<c r="{chr(65+j)}{i}" t="inlineStr"><is><t>{escape(str(value))}</t></is></c>'
                for j, value in enumerate(row)
            ]
            body.append(f'<row r="{i}">{"".join(cells)}</row>')
        with ZipFile(path, "w") as archive:
            archive.writestr(
                "xl/worksheets/sheet1.xml",
                '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                f'<sheetData>{"".join(body)}</sheetData></worksheet>',
            )
    return path


@pytest.mark.postgres
@pytest.mark.parametrize("extension", ["csv", "xlsx"])
def test_file_ledger_to_real_governed_outcome_with_rollback_and_replay(postgres_url, tmp_path, monkeypatch, extension):
    monkeypatch.setenv("BAIOS_IN05_SYNTHETIC_ONLY", "1")
    core = Container(postgres_url)
    run = core.unit_of_work.run
    tenant, experiment, batch = uuid4(), uuid4(), uuid4()
    registry = configured_identities(json.dumps([
        {"id": role, "kind": "user", "role": role, "token": f"synthetic-{role}"}
        for role in ("owner", "reader")
    ]))
    gateway = OutcomeIdentityGateway(core, registry, tenant)
    owner = gateway.resolve("synthetic-owner")
    reviewer = gateway.resolve("synthetic-reader")
    ledger = SyntheticImportStore(core, tenant)
    run(owner.init)
    run(ledger.init)
    run(lambda: initialize_handoff(ledger))
    core.bus.subscribe(SyntheticImportRecorded, ledger.consume)
    anchor = datetime.now(UTC)
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls.current if tz is None else cls.current.astimezone(tz)
    Clock.current = anchor - timedelta(days=2)
    monkeypatch.setattr(outcome_store, "datetime", Clock)
    run(lambda: owner.create(experiment, Clock.fromtimestamp((anchor - timedelta(days=1)).timestamp(), UTC),
                             Clock.fromtimestamp((anchor + timedelta(days=1)).timestamp(), UTC), "synthetic"))
    members = []
    for n in range(4):
        member = core.customer_club.enroll(f"090000010{n:02}", None, consent=True, request_id=uuid4()).member_id
        members.append(member)
        run(lambda: owner.register_synthetic_member(core, member, uuid4()))
        run(lambda: owner.consent(member, True))
        run(lambda: owner.assign(experiment, member, "T" if n < 2 else "C"))
    core.outbox_processor.process_pending()
    path = make_file(tmp_path, extension, anchor)
    rows, receipt = preview_file(path, "C")
    binding = {row["id"]: (members[i], uuid4()) for i, row in enumerate(x for x in rows if x["kind"] == "SALE")}
    assert run(lambda: commit_file(ledger, batch, path, "C", receipt["approval_digest"]))

    def handoff(token="synthetic-owner", targets=binding, import_store=ledger):
        return integrate_synthetic_batch(gateway, token, import_store, batch, experiment, targets)

    with pytest.raises(PermissionError, match="Locked experiment"):
        handoff()
    run(lambda: owner.lock(experiment))
    Clock.current = anchor
    with pytest.raises(ValueError, match="Undelivered"):
        handoff()
    with pytest.raises(PermissionError, match="Authentication required"):
        handoff("not-issued")
    with pytest.raises(PermissionError, match="Denied"):
        handoff("synthetic-reader")
    with pytest.raises(PermissionError, match="scope"):
        handoff(import_store=SyntheticImportStore(core, uuid4()))
    assert core.outbox_processor.process_pending() == 1
    assert run(ledger.counts) == (1, 3, 1)
    with pytest.raises(ValueError, match="identity mapping"):
        handoff(targets={})
    run(lambda: owner.consent(members[1], False))
    with pytest.raises(PermissionError, match="scoped consent"):
        handoff()
    run(lambda: owner.consent(members[1], True))
    assert not core.customer_club.history(members[0], limit=10, offset=0)

    original = outcome_store.GovernedOutcomeStore.record_financial_purchase
    def fail_second(store, core, member, *args):
        if member == members[1]:
            raise RuntimeError("synthetic interruption")
        return original(store, core, member, *args)

    with monkeypatch.context() as injected:
        injected.setattr(outcome_store.GovernedOutcomeStore, "record_financial_purchase", fail_second)
        with pytest.raises(RuntimeError, match="synthetic interruption"):
            handoff()
    assert not core.customer_club.history(members[0], limit=10, offset=0)
    with owner.s.cursor() as cursor:
        for query in (
            "SELECT count(*) AS n FROM in08_outcome_handoff",
            "SELECT count(*) AS n FROM in05_purchase",
            "SELECT count(*) AS n FROM in05_activity",
            "SELECT count(*) AS n FROM baios_outbox WHERE event_type = 'ClubActivityRecorded'",
        ):
            cursor.execute(query)
            assert cursor.fetchone()["n"] == 0

    result = handoff()
    assert result == {"inserted": 2, "replayed": 0, "batch_digest": receipt["approval_digest"],
                      "coverage_ref": None, "commercial_approval": False}
    assert handoff() == {**result, "inserted": 0, "replayed": 2}
    altered = dict(binding)
    sale = next(iter(altered))
    altered[sale] = (altered[sale][0], uuid4())
    with pytest.raises(ValueError, match="Conflicting batch"):
        handoff(targets=altered)

    with owner.s.cursor() as cursor:
        cursor.execute("SELECT sales, cogs FROM in05_purchase ORDER BY cogs")
        assert cursor.fetchall() == [{"sales": 80, "cogs": 40}, {"sales": 80, "cogs": 50}]
        cursor.execute("SELECT count(*) n FROM in05_operation_audit WHERE operation = 'financial_purchase'")
        assert cursor.fetchone()["n"] == 2
        cursor.execute("SELECT count(*) n FROM baios_outbox WHERE event_type = 'ClubActivityRecorded'")
        assert cursor.fetchone()["n"] == 2
    assert run(lambda: owner.evaluate(experiment))["status"] == "INCONCLUSIVE"
    ref = uuid4()
    run(lambda: owner.register_synthetic_evidence(experiment, ref, costs_complete=False))
    with pytest.raises(ValueError, match="incomplete"):
        run(lambda: reviewer.attest(experiment, ref))
    ref = uuid4()
    run(lambda: owner.register_synthetic_evidence(experiment, ref, costs_complete=True))
    run(lambda: reviewer.attest(experiment, ref))
    assert run(lambda: reviewer.evaluate(experiment))["status"] == "SYNTHETIC_ONLY"
