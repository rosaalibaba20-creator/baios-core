import json
import subprocess
import sys

import pytest

from bootstrap.container import Container
from bootstrap.contract_cli import main


def test_contract_cli_reports_missing_database_configuration(capsys):
    assert main(["get", "--contract-id", "C-MISSING"]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert json.loads(output.err) == {"error": "database_not_configured"}


@pytest.mark.postgres
def test_contract_cli_creates_replays_and_reads_a_persisted_contract(
    postgres_url, monkeypatch
):
    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "bootstrap.contract_cli", *args],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )

    def create(title="قرارداد آزمایشی", end_date="2027-11-01", *, contract_id="C-CLI", customer_id="CU-TEST"):
        return cli(
            "create", "--contract-id", contract_id, "--customer-id", customer_id,
            "--title", title, "--start-date", "2026-11-01", "--end-date", end_date,
        )

    for field in ("contract_id", "customer_id"):
        rejected = create(**{field: "  "})
        assert rejected.returncode == 2
        assert rejected.stdout == ""
        assert json.loads(rejected.stderr) == {
            "error": "invalid_contract", "detail": f"{field} must contain non-whitespace text.",
        }
    assert Container(postgres_url).outbox_repository.get_unprocessed() == []

    created = create()
    replay = create()
    fetched = cli("get", "--contract-id", "C-CLI")
    assert [result.returncode for result in (created, replay, fetched)] == [0, 0, 0]
    assert json.loads(created.stdout) == json.loads(replay.stdout) == json.loads(fetched.stdout)
    assert json.loads(fetched.stdout) == {
        "id": "C-CLI",
        "customer_id": "CU-TEST",
        "title": "قرارداد آزمایشی",
        "start_date": "2026-11-01",
        "end_date": "2027-11-01",
    }

    conflict = create(title="عنوان متفاوت")
    assert conflict.returncode == 4
    assert json.loads(conflict.stderr) == {"error": "contract_conflict"}

    invalid = create(end_date="2027-02-30")
    assert invalid.returncode == 2
    assert json.loads(invalid.stderr)["error"] == "invalid_contract"

    missing = cli("get", "--contract-id", "C-MISSING")
    assert missing.returncode == 3
    assert json.loads(missing.stderr) == {"error": "contract_not_found"}

    pending, = Container(postgres_url).outbox_repository.get_unprocessed()
    assert pending.payload == {"contract_id": "C-CLI"}
    assert pending.attempt_count == 0


@pytest.mark.postgres
def test_contract_cli_reports_database_failure_without_details(empty_postgres_url, monkeypatch, capsys):
    monkeypatch.setenv("BAIOS_DATABASE_URL", empty_postgres_url)

    assert main(["get", "--contract-id", "C-NOT-READY"]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert json.loads(output.err) == {"error": "database_error", "sqlstate": "42P01"}
