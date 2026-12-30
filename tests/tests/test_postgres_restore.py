import json
import os
import shutil
import sys
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from application.commands.create_contract import CreateContractCommand
from application.use_cases import insurance_renewals
from bootstrap.container import Container
from bootstrap.postgres_cli import main as postgres_cli
from domains.contracts.events.contract_created import ContractCreated
from domains.insurance.renewal_follow_up_recorded import RenewalFollowUpRecorded
from infrastructure.database.schemas.postgres_schema import initialize_postgres_schema
from presentation import http_api
from presentation.http_api import create_app


pytestmark = pytest.mark.postgres


@pytest.fixture
def backup_databases():
    test_url = os.getenv("BAIOS_TEST_POSTGRES_URL")
    if not test_url:
        pytest.skip("set BAIOS_TEST_POSTGRES_URL to run the PostgreSQL restore drill")
    if not os.getenv("BAIOS_TEST_POSTGRES_CONTAINER") and not (
        shutil.which("pg_dump") and shutil.which("pg_restore")
    ):
        pytest.skip("install pg_dump and pg_restore to run the PostgreSQL restore drill")

    created = []
    with psycopg.connect(test_url, autocommit=True) as admin:
        try:
            for role in ("source", "target"):
                name = f"baios_test_{role}_{uuid4().hex}"
                admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(
                    sql.Identifier(name)
                ))
                created.append(name)

            yield tuple(make_conninfo(test_url, dbname=name) for name in created)
        finally:
            for name in reversed(created):
                admin.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))


def run_pg_client(tool, url, *arguments, stdin=None, stdout=None):
    connection = conninfo_to_dict(url)
    password = connection.pop("password", None)
    env = {name: value for name, value in os.environ.items() if not name.startswith("PG")}
    if password is not None:
        env["PGPASSWORD"] = password
    service = os.getenv("BAIOS_TEST_POSTGRES_CONTAINER")
    if service:
        # Match the client version to the PostgreSQL service, not the runner image.
        command = [
            "docker", "exec", "-i", "--env", "PGPASSWORD", service, tool,
            "--no-password", "--username", connection["user"], "--dbname", connection["dbname"],
        ]
    else:
        command = [tool, "--no-password", "--dbname", make_conninfo(**connection)]
    subprocess.run(
        [*command, *arguments],
        env=env,
        stdin=stdin,
        stdout=stdout,
        check=True,
        timeout=60,
    )


def migrate(container):
    session = container.database_provider.session
    container.unit_of_work.run(lambda: initialize_postgres_schema(session))


def migration_history(container):
    with container.database_provider.session.cursor() as cursor:
        cursor.execute("SELECT version, applied_at FROM baios_schema_migrations ORDER BY version")
        return cursor.fetchall()


def restore_database(source_url, target_url, archive):
    with archive.open("wb") as output:
        run_pg_client("pg_dump", source_url, "--format=custom", stdout=output)
    restore_archive(target_url, archive)


def restore_archive(target_url, archive):
    with archive.open("rb") as input_file:
        run_pg_client(
            "pg_restore", target_url, "--exit-on-error", "--single-transaction",
            "--no-owner", "--no-privileges", stdin=input_file,
        )


def test_logical_restore_preserves_contracts_audit_and_delivery(
    backup_databases, tmp_path, monkeypatch, capsys
):
    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 11, 20, tzinfo=UTC).astimezone(tz)

    monkeypatch.setattr(http_api, "datetime", FixedDateTime)
    source_url, target_url = backup_databases
    source = Container(source_url)
    migrate(source)
    monkeypatch.setenv(
        "BAIOS_SANDBOX_IDENTITIES",
        json.dumps([{
            "id": "restore-drill", "kind": "service", "role": "writer",
            "token": "synthetic-restore-token",
        }]),
    )
    headers = {"Authorization": "Bearer synthetic-restore-token"}
    contracts = {}
    audit_ids = {}
    events = {}

    with TestClient(create_app(source)) as client:
        for label in ("delivered", "pending"):
            contract = {
                "contract_id": f"restore-{label}",
                "customer_id": "synthetic-restore-customer",
                "title": "PostgreSQL restore drill",
                "start_date": "2026-11-20",
                "end_date": "2026-12-20",
            }
            response = client.post("/v1/contracts", json=contract, headers=headers)
            assert response.status_code == 200
            contracts[label] = response.json()
            audit_ids[label] = UUID(response.headers["X-Request-ID"])
            message, = source.outbox_repository.get_unprocessed()
            events[label] = message.message_id
            if label == "delivered":
                assert source.outbox_processor.process_pending() == 1

        recommendation_path = "/v1/contracts/recommendations"
        recommendation_params = {"contract_id": contracts["pending"]["contract_id"]}
        recommendation = client.get(recommendation_path, params=recommendation_params, headers=headers)
        assert recommendation.status_code == 200
        assert recommendation.json() == {
            "as_of": "2026-11-20",
            "recommendation": "review_renewal",
            "reason": "within_renewal_window",
            "days_until_end": 30,
        }
        recommendation_id = UUID(recommendation.headers["X-Request-ID"])

    with psycopg.connect(target_url) as target:
        assert target.execute("SELECT to_regclass('baios_outbox')").fetchone() == (None,)

    restored = Container(target_url)
    with TestClient(create_app(restored)) as client:
        assert client.get("/health/live").status_code == 200
        assert client.get("/health/ready").status_code == 503
    monkeypatch.setenv("BAIOS_DATABASE_URL", target_url)
    monkeypatch.setattr(sys, "argv", ["postgres_cli", "db-readiness"])
    capsys.readouterr()
    with pytest.raises(SystemExit) as unavailable:
        postgres_cli()
    assert unavailable.value.code == 1
    assert json.loads(capsys.readouterr().out) == {"status": "not_ready"}

    restore_database(source_url, target_url, tmp_path / "baios-restore.dump")

    with TestClient(create_app(restored)) as client:
        ready = client.get("/health/ready")
        assert ready.status_code == 200
        assert ready.json() == {"status": "ready"}
    postgres_cli()
    assert json.loads(capsys.readouterr().out) == {"status": "ready"}

    baseline = migration_history(source)
    assert [row["version"] for row in baseline] == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
    assert migration_history(restored) == baseline
    migrate(restored)
    assert migration_history(restored) == baseline

    source_audit = source.repository_provider.access_audit_repository
    restored_audit = restored.repository_provider.access_audit_repository
    recommendation_audit = restored_audit.get_by_request_id(recommendation_id)
    assert recommendation_audit == source_audit.get_by_request_id(recommendation_id)
    assert (recommendation_audit.action, recommendation_audit.http_status) == ("recommend", 200)
    with TestClient(create_app(restored)) as client:
        repeated = client.get(recommendation_path, params=recommendation_params, headers=headers)
        assert repeated.status_code == 200
        assert repeated.json() == recommendation.json()
        repeated_id = UUID(repeated.headers["X-Request-ID"])
        assert repeated_id != recommendation_id
        repeated_audit = restored_audit.get_by_request_id(repeated_id)
        assert (repeated_audit.action, repeated_audit.decision, repeated_audit.http_status) == (
            "recommend", "allowed", 200,
        )

        for label, contract in contracts.items():
            read = client.get(
                "/v1/contracts", params={"contract_id": contract["contract_id"]}, headers=headers
            )
            assert read.status_code == 200
            assert read.json() == contract
            decision = restored_audit.get_by_request_id(audit_ids[label])
            assert decision == source_audit.get_by_request_id(audit_ids[label])
            assert (decision.actor_id, decision.decision, decision.http_status) == (
                "restore-drill", "allowed", 200,
            )
            restored_message = restored.outbox_repository.get_by_id(events[label])
            assert vars(restored_message) == vars(source.outbox_repository.get_by_id(events[label]))

    counts = restored.outbox_repository.get_status_counts()
    assert (counts["processed"], counts["pending"]) == (1, 1)
    assert restored.processed_event_repository.exists(events["delivered"])
    assert not restored.processed_event_repository.exists(events["pending"])

    def check_trace(label, *, processed, attempts):
        capsys.readouterr()
        monkeypatch.setattr(
            sys, "argv",
            ["postgres_cli", "outbox-trace", "--request-id", str(audit_ids[label])],
        )
        postgres_cli()
        output = capsys.readouterr()
        assert output.err == ""
        assert json.loads(output.out) == [{
            "message_id": events[label],
            "processed": processed,
            "dead_letter": False,
            "attempt_count": attempts,
        }]

    check_trace("delivered", processed=True, attempts=1)
    check_trace("pending", processed=False, attempts=0)
    received = []
    restored.bus.subscribe(ContractCreated, received.append)
    assert restored.outbox_processor.process_pending() == 1
    assert [event.event_id for event in received] == [events["pending"]]
    assert Container(target_url).outbox_processor.process_pending() == 0
    assert restored.processed_event_repository.exists(events["pending"])
    check_trace("delivered", processed=True, attempts=1)
    check_trace("pending", processed=True, attempts=1)


def test_restore_preserves_outbox_retry_budget_and_dead_letters(backup_databases, tmp_path):
    source_url, target_url = backup_databases
    source = Container(source_url)
    migrate(source)

    def fail(event):
        raise RuntimeError(f"synthetic failure for {event.contract_id}")

    source.bus.subscribe(ContractCreated, fail)
    snapshots = {}
    for label, remaining in (("recover", 1), ("exhaust", 1), ("quarantined", 0)):
        request_id = uuid4()
        source.create_contract_handler.handle(CreateContractCommand(
            label, "synthetic-customer", "Delivery recovery",
            "2026-11-01", "2026-12-01", request_id=request_id,
        ))
        trace, = source.outbox_repository.trace_request(request_id)
        message_id = trace["message_id"]
        message = source.outbox_repository.get_by_id(message_id)
        for _ in range(message.max_attempts - remaining):
            assert not source.outbox_processor.process_message(message_id)
        saved = source.outbox_repository.get_by_id(message_id)
        assert saved.attempt_count == message.max_attempts - remaining
        assert saved.last_error == f"synthetic failure for {label}"
        assert saved.is_dead_letter() == (remaining == 0)
        snapshots[label] = saved

    restore_database(source_url, target_url, tmp_path / "outbox-retry.dump")
    target = Container(target_url)
    assert not target.processed_event_repository.get_all()
    for saved in snapshots.values():
        restored = target.outbox_repository.get_by_id(saved.message_id)
        assert restored.to_envelope() == saved.to_envelope()
        assert restored.attempt_count == saved.attempt_count
        assert restored.max_attempts == saved.max_attempts
        assert restored.last_error == saved.last_error
        assert restored.is_dead_letter() == saved.is_dead_letter()
        assert restored.can_retry() == saved.can_retry()

    attempted = []

    def retry(event):
        attempted.append(event.event_id)
        if event.contract_id == "exhaust":
            raise RuntimeError("final synthetic failure")

    target.bus.subscribe(ContractCreated, retry)
    result = target.outbox_processor.process_batch()
    assert (result.selected, result.delivered) == (2, 1)
    recovered_id = snapshots["recover"].message_id
    exhausted_id = snapshots["exhaust"].message_id
    assert set(attempted) == {recovered_id, exhausted_id}
    assert len(attempted) == 2

    restarted = Container(target_url)
    assert restarted.outbox_processor.process_batch().selected == 0
    assert restarted.processed_event_repository.get_all() == {recovered_id}
    delivered = restarted.outbox_repository.get_by_id(recovered_id)
    assert delivered.is_processed() and delivered.last_error is None
    assert delivered.attempt_count == delivered.max_attempts
    dead = {m.message_id: m for m in restarted.dead_letter_repository.get_all()}
    original = snapshots["quarantined"]
    assert set(dead) == {exhausted_id, original.message_id}
    assert dead[original.message_id].last_error == original.last_error
    assert dead[exhausted_id].last_error == "final synthetic failure"
    assert all(m.attempt_count == m.max_attempts for m in dead.values())


def test_logical_restore_preserves_renewal_metrics_and_pending_event(
    backup_databases, tmp_path, monkeypatch,
):
    source_url, target_url = backup_databases
    source = Container(source_url)
    migrate(source)
    monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES", json.dumps([{
        "id": "restore-operator", "kind": "user", "role": "writer", "token": "synthetic-operator",
    }]))
    headers = {"Authorization": "Bearer synthetic-operator"}
    current = datetime(2026, 11, 21, 18, tzinfo=UTC)

    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return current.astimezone(tz)

    monkeypatch.setattr(insurance_renewals, "datetime", FixedDateTime)
    expiry = "2026-11-21"
    metrics_path = "/v1/insurance/renewals/metrics"
    period = {"from_date": expiry, "to_date": expiry}
    with TestClient(create_app(source)) as client:
        for policy_id in ("RESTORE-FOLLOWED", "RESTORE-MISSED"):
            response = client.post("/v1/insurance/policies", headers=headers, json={
                "policy_id": policy_id, "start_date": "2026-11-01", "end_date": expiry,
            })
            assert response.status_code == 200

        confirmation = client.post(
            "/v1/insurance/renewals/RESTORE-FOLLOWED/follow-up", headers=headers,
        )
        assert confirmation.status_code == 200
        confirmation_id = UUID(confirmation.headers["X-Request-ID"])
        current = datetime(2026, 11, 21, 20, 30, tzinfo=UTC)
        baseline = client.get(metrics_path, params=period, headers=headers)
        assert baseline.status_code == 200
        assert baseline.json() == {
            **period, "expired_count": 2, "followed_up_on_time_count": 1,
            "followed_up_percentage": 50,
        }
    pending, = source.outbox_repository.get_unprocessed()
    assert pending.request_id == confirmation_id

    restore_database(source_url, target_url, tmp_path / "insurance-restore.dump")
    restored = Container(target_url)
    with TestClient(create_app(restored)) as client:
        assert client.get("/health/ready").status_code == 200
        report = client.get(metrics_path, params=period, headers=headers)
        assert report.status_code == 200
        assert report.json() == baseline.json()

    origin_audit = source.repository_provider.access_audit_repository
    restored_audit = restored.repository_provider.access_audit_repository
    baseline_id = UUID(baseline.headers["X-Request-ID"])
    for request_id in (confirmation_id, baseline_id):
        assert restored_audit.get_by_request_id(request_id) == origin_audit.get_by_request_id(request_id)
    report_id = UUID(report.headers["X-Request-ID"])
    assert report_id != baseline_id
    report_audit = restored_audit.get_by_request_id(report_id)
    assert (report_audit.action, report_audit.http_status) == ("renewals_metrics", 200)

    restored_message, = restored.outbox_repository.get_unprocessed()
    assert restored_message.message_id == pending.message_id
    assert restored_message.request_id == confirmation_id
    delivered = []
    restored.event_bus.subscribe(RenewalFollowUpRecorded, delivered.append)
    assert restored.outbox_processor.process_pending() == 1
    assert Container(target_url).outbox_processor.process_pending() == 0
    event, = delivered
    assert (event.event_id, event.policy_id) == (pending.message_id, "RESTORE-FOLLOWED")


def test_failed_logical_restore_rolls_back_and_same_archive_can_be_retried(
    backup_databases, tmp_path, capfd,
):
    source_url, target_url = backup_databases
    source = Container(source_url)
    migrate(source)
    source.create_contract_handler.handle(CreateContractCommand(
        "restore-retry", "synthetic-customer", "Restore retry",
        "2026-11-01", "2026-12-01",
    ))
    pending, = source.outbox_repository.get_unprocessed()
    archive = tmp_path / "restore-retry.dump"

    # The index name collides only in the post-data phase of pg_restore.
    with psycopg.connect(target_url) as target:
        target.execute("CREATE TABLE restore_sentinel (id integer)")
        target.execute("INSERT INTO restore_sentinel VALUES (7)")
        target.execute("CREATE INDEX baios_outbox_pending_idx ON restore_sentinel (id)")

    with pytest.raises(subprocess.CalledProcessError):
        restore_database(source_url, target_url, archive)
    assert "baios_outbox_pending_idx" in capfd.readouterr().err

    restored = Container(target_url)
    assert not restored.database_provider.is_ready()
    with psycopg.connect(target_url) as target:
        assert target.execute(
            "SELECT to_regclass('baios_contracts'), to_regclass('baios_outbox'), "
            "to_regclass('baios_schema_migrations')"
        ).fetchone() == (None, None, None)
        assert target.execute("SELECT id FROM restore_sentinel").fetchall() == [(7,)]
        target.execute("DROP INDEX baios_outbox_pending_idx")

    restore_archive(target_url, archive)
    assert restored.database_provider.is_ready()
    assert migration_history(restored) == migration_history(source)
    contract = restored.get_contract_use_case.execute("restore-retry")
    assert contract.title == "Restore retry"
    recovered, = restored.outbox_repository.get_unprocessed()
    assert recovered.message_id == pending.message_id
    assert restored.outbox_processor.process_pending() == 1
    assert restored.outbox_processor.process_pending() == 0


def test_customer_club_restore_preserves_activity_and_monitoring(
    backup_databases, tmp_path, monkeypatch,
):
    from application.use_cases import customer_club

    current_time = datetime(2026, 1, 14, 12, tzinfo=UTC)

    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return current_time.astimezone(tz)

    monkeypatch.setattr(customer_club, "datetime", FixedDateTime)
    source_url, target_url = backup_databases
    source = Container(source_url)
    migrate(source)
    monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES", json.dumps([
        {"id": "restore-seller", "kind": "user", "role": "writer", "token": "synthetic-seller"},
        {"id": "restore-owner", "kind": "user", "role": "owner", "token": "synthetic-owner"},
    ]))
    seller = {"Authorization": "Bearer synthetic-seller"}
    owner = {"Authorization": "Bearer synthetic-owner"}
    members_path = "/v1/customer-club/members"
    report_path = "/v1/customer-club/report"
    recommendation_path = "/v1/customer-club/recommendation"
    report_dates = {"from_date": "2026-01-15", "to_date": "2026-01-15"}
    expected_report = dict(report_dates, new_members=0, purchases=0, visits=1, returning_members=1)
    owner_only_paths = {report_path: "club_report", recommendation_path: "club_recommendation"}

    def seller_denials(client):
        requests = {}
        for path, action in owner_only_paths.items():
            denied = client.get(path, params=report_dates, headers=seller)
            assert denied.status_code == 403
            assert denied.json() == {"detail": "owner_permission_required"}
            requests[action] = denied.headers["X-Request-ID"]
        return requests

    expected_recommendation = dict(
        report_dates, previous_from_date="2026-01-14", previous_to_date="2026-01-14",
        returning_members=1, previous_returning_members=0, reason="no_decline_in_returning_members",
    )
    with TestClient(create_app(source)) as client:
        enrolled = client.post(
            members_path, json={"mobile": "۰۹۰۰۰۰۰۰۰۰۸", "consent": True, "policy_version": "sandbox-v1", "operation_id": str(uuid4())}, headers=seller,
        )
        assert enrolled.status_code == 200
        member = enrolled.json()
        activity_path = f"{members_path}/{member['member_id']}/activities"
        earlier = client.post(
            activity_path, json={"activity_id": str(uuid4()), "kind": "purchase"}, headers=seller,
        )
        assert earlier.status_code == 200
        delivered_ids = {message.message_id for message in source.outbox_repository.get_unprocessed()}
        assert len(delivered_ids) == 2
        assert source.outbox_processor.process_pending() == 2
        assert source.processed_event_repository.get_all() == delivered_ids
        current_time = datetime(2026, 1, 15, 12, tzinfo=UTC)
        recorded = client.post(
            activity_path, json={"activity_id": str(uuid4()), "kind": "visit"}, headers=seller,
        )
        assert recorded.status_code == 200
        activity_request = UUID(recorded.headers["X-Request-ID"])
        report = client.get(report_path, params=report_dates, headers=owner)
        assert report.status_code == 200
        assert report.json() == expected_report
        recommendation = client.get(recommendation_path, params=report_dates, headers=owner)
        assert recommendation.status_code == 200
        assert recommendation.json() == expected_recommendation
        source_denials = seller_denials(client)
    recommendation_request = recommendation.headers["X-Request-ID"]
    pending, = source.outbox_repository.get_unprocessed()

    target = Container(target_url)
    with TestClient(create_app(target)) as client:
        assert client.get("/health/ready").status_code == 503
        restore_database(source_url, target_url, tmp_path / "customer-club.dump")
        assert client.get("/health/ready").status_code == 200
        found = client.post(members_path + "/lookup", json={"mobile": "+989000000008"}, headers=seller)
        assert found.status_code == 200
        assert found.json() == member
        history = client.get(activity_path, headers=seller)
        assert history.status_code == 200
        assert history.json() == [recorded.json(), earlier.json()]
        report = client.get(report_path, params=report_dates, headers=owner)
        assert report.status_code == 200
        assert report.json() == expected_report
        recommendation = client.get(recommendation_path, params=report_dates, headers=owner)
        assert recommendation.status_code == 200
        assert recommendation.json() == expected_recommendation
        target_denials = seller_denials(client)
    assert len(set(source_denials.values()) | set(target_denials.values())) == 4
    # The backup must preserve delivery markers, not just hide already-delivered rows from the worker.
    assert target.processed_event_repository.get_all() == delivered_ids
    restored, = target.outbox_repository.get_unprocessed()
    assert (restored.message_id, restored.request_id) == (pending.message_id, activity_request)
    assert restored.payload == {
        "member_id": member["member_id"], "activity_id": recorded.json()["activity_id"], "kind": "visit",
    }

    def run_cli(*arguments):
        return subprocess.run(
            [sys.executable, "-m", "bootstrap.postgres_cli", *arguments],
            env=dict(os.environ, BAIOS_DATABASE_URL=target_url),
            capture_output=True, text=True, timeout=10, check=False,
        )

    trace_arguments = ("--request-id", str(activity_request))
    audit = run_cli("audit-trace", *trace_arguments)
    assert audit.returncode == 0
    assert json.loads(audit.stdout) == {
        "action": "club_record_activity", "decision": "allowed", "http_status": 200,
    }
    a1_audit = run_cli("audit-trace", "--request-id", recommendation_request)
    assert a1_audit.returncode == 0
    assert json.loads(a1_audit.stdout) == {
        "action": "club_recommendation", "decision": "allowed", "http_status": 200,
    }
    for denials in (source_denials, target_denials):
        for action, request_id in denials.items():
            decision = run_cli("audit-trace", "--request-id", request_id)
            assert (decision.returncode, decision.stderr) == (0, "")
            assert json.loads(decision.stdout) == {
                "action": action, "decision": "forbidden", "http_status": None,
            }
    trace = run_cli("outbox-trace", *trace_arguments)
    assert trace.returncode == 0
    assert json.loads(trace.stdout) == [{
        "message_id": pending.message_id, "processed": False, "dead_letter": False, "attempt_count": 0,
    }]

    monitor = ("outbox-status", "--warn-pending-age-seconds", "1")
    warning = run_cli(*monitor)
    assert warning.returncode == 3
    assert json.loads(warning.stdout)["pending_age_warning"] is True
    with target.database_provider.connection.connect() as blocker:
        blocker.execute("LOCK TABLE baios_outbox IN ACCESS EXCLUSIVE MODE")
        failed = run_cli(*monitor)
    assert failed.returncode == 1
    assert failed.stdout == ""
    assert json.loads(failed.stderr) == {"error": "database_operation_failed"}

    worker_args = ("process-outbox", "--batch-size", "100", "--json")
    first_pass = run_cli(*worker_args)
    assert first_pass.returncode == 0
    assert json.loads(first_pass.stdout) == {"selected": 1, "delivered": 1, "not_delivered": 0}
    assert target.processed_event_repository.get_all() == delivered_ids | {pending.message_id}
    second_pass = run_cli(*worker_args)
    assert second_pass.returncode == 0
    assert json.loads(second_pass.stdout) == {"selected": 0, "delivered": 0, "not_delivered": 0}
    healthy = run_cli(*monitor)
    assert healthy.returncode == 0
    assert json.loads(healthy.stdout)["pending_age_warning"] is False
    trace = run_cli("outbox-trace", *trace_arguments)
    assert trace.returncode == 0
    assert json.loads(trace.stdout) == [{
        "message_id": pending.message_id, "processed": True, "dead_letter": False, "attempt_count": 1,
    }]


def test_in05_logical_restore_and_full_projection_reconciliation(
    backup_databases, tmp_path, monkeypatch,
):
    from datetime import timedelta
    from hashlib import sha256
    from time import monotonic
    from infrastructure.outcome_projection import OutcomeProjection
    from infrastructure.outcome_store import GovernedOutcomeStore
    from infrastructure.outcome_runtime import SandboxProjectionRuntime
    from infrastructure import outcome_store

    monkeypatch.setenv("BAIOS_IN05_SYNTHETIC_ONLY","1")
    source_url,target_url=backup_databases
    source=Container(source_url)
    migrate(source)
    tenant,actor,experiment=uuid4(),uuid4(),uuid4()
    def store_for(container):
        return GovernedOutcomeStore(OutcomeProjection(container.database_provider.session,tenant),actor,"owner")
    store=store_for(source)
    run=source.unit_of_work.run
    run(store.init)
    anchor = datetime.now(UTC)
    class Clock(datetime):
        current = anchor - timedelta(days=2)
        @classmethod
        def now(cls,tz=None):
            return cls.current if tz is None else cls.current.astimezone(tz)
    monkeypatch.setattr(outcome_store,"datetime",Clock)
    run(lambda:store.create(experiment,Clock.fromtimestamp((anchor-timedelta(days=1)).timestamp(),UTC),
        Clock.fromtimestamp((anchor+timedelta(days=1)).timestamp(),UTC),"synthetic restore"))
    members=[]
    for n in range(4):
        member=source.customer_club.enroll(f"091233338{n:02d}",None,consent=True,request_id=uuid4()).member_id
        members.append(member)
        run(lambda:store.register_synthetic_member(source,member,uuid4()))
        run(lambda:store.consent(member,True))
        run(lambda:store.assign(experiment,member,"T" if n<2 else "C"))
    run(lambda:store.lock(experiment))
    Clock.current = anchor
    runtime=SandboxProjectionRuntime(source,store)
    runtime.enable()
    purchase,request=uuid4(),uuid4()
    assert run(lambda:store.record_financial_purchase(source,members[0],purchase,uuid4(),100,60,request))
    assert run(lambda:store.refund(purchase,uuid4(),10,5))
    source.outbox_processor.process_pending()
    runtime.disable()
    missed=uuid4()
    source.customer_club.record_activity(members[2],uuid4(),"visit",request_id=missed)
    source.outbox_processor.process_pending()
    runtime.enable()
    gap=runtime.reconcile()
    assert gap["status"]=="INCONCLUSIVE" and gap["missing"]==1
    message_id=source.outbox_repository.trace_request(missed)[0]["message_id"]
    assert runtime.replay_processed([message_id])==1
    assert runtime.replay_processed([message_id])==0
    baseline=runtime.reconcile()
    assert baseline=={"status":"MATCHED","core":2,"outbox":2,"projection":2,
        "missing":0,"extra":0,"unmatched_events":0,"invalid":0,"pending_or_dead_letter":0}
    # Detect a payload mismatch even though the row counts remain equal.
    def corrupt(kind):
        with store.s.cursor() as c:
            c.execute("UPDATE in05_activity SET kind=%s WHERE tenant_id=%s AND activity_id=%s",
                (kind,tenant,purchase))
    run(lambda:corrupt("visit"))
    assert runtime.reconcile()["invalid"]==1
    run(lambda:corrupt("purchase"))
    assert runtime.reconcile()==baseline
    reviewer=GovernedOutcomeStore(OutcomeProjection(source.database_provider.session,tenant),uuid4(),"reviewer")
    ref=uuid4()
    run(lambda:store.register_synthetic_evidence(experiment,ref,costs_complete=True))
    run(lambda:reviewer.attest(experiment,ref))
    result=run(lambda:store.evaluate(experiment))
    assert result["incremental_net"]==35
    pending=uuid4()
    source.customer_club.record_activity(members[1],uuid4(),"visit",request_id=pending)
    pending_id=source.outbox_repository.trace_request(pending)[0]["message_id"]
    assert runtime.reconcile()["missing"]==1
    assert runtime.reconcile()["pending_or_dead_letter"]==1
    def snapshot(container):
        tables=("in05_schema_migration","in05_single_organization","in05_fixture_member",
            "in05_experiment","in05_assignment","in05_consent","in05_consent_audit",
            "in05_consent_proof","in05_activity","in05_purchase","in05_refund",
            "in05_cost","in05_evidence","in05_sandbox_evidence","in05_operation_audit",
            "in05_http_receipt","in05_action","baios_club_members","baios_club_activities",
            "baios_outbox","baios_processed_events","baios_access_audit","baios_schema_migrations")
        with container.database_provider.session.cursor() as c:
            return {table:read_table(c,table) for table in tables}
    def read_table(cursor,table):
        cursor.execute(sql.SQL("SELECT to_jsonb(t)::text AS row FROM {} t ORDER BY 1").format(sql.Identifier(table)))
        return [r["row"] for r in cursor.fetchall()]
    origin=snapshot(source)
    archive=tmp_path/"in05-synthetic.dump"
    with psycopg.connect(target_url) as conn:
        assert conn.execute("SELECT to_regclass('in05_activity')").fetchone()==(None,)
    started=monotonic()
    restore_database(source_url,target_url,archive)
    elapsed=monotonic()-started
    digest=sha256(archive.read_bytes()).hexdigest()
    target=Container(target_url)
    recovered=store_for(target)
    assert snapshot(target)==origin
    target.unit_of_work.run(recovered.init)
    assert snapshot(target)==origin
    recovery=SandboxProjectionRuntime(target,recovered)
    recovery.enable()
    assert recovery.reconcile()==runtime.reconcile()
    assert target.unit_of_work.run(lambda:recovered.evaluate(experiment))==result
    assert target.outbox_processor.process_pending()==1
    assert target.outbox_processor.process_pending()==0
    final=recovery.reconcile()
    assert final==dict(baseline,core=3,outbox=3,projection=3)
    assert target.outbox_repository.get_by_id(pending_id).processed
    assert not source.outbox_repository.get_by_id(pending_id).processed
    assert target.unit_of_work.run(lambda:recovered.evaluate(experiment))["status"]=="INCONCLUSIVE"
    print("IN05_RESTORE_EVIDENCE "+json.dumps({"archive_sha256":digest,
        "archive_bytes":archive.stat().st_size,"dump_restore_seconds":round(elapsed,3),
        "matched_tables":len(origin),"before_restore":baseline,"after_recovery":final,
        "gap_detected":True,"tamper_detected":True,"net_before_restore":35,
        "pending_processed_once":True,"source_unchanged":True},sort_keys=True))


def test_consent_evidence_survives_logical_backup_and_restore(backup_databases, tmp_path):
    from domains.customer_club.consent_evidence import ConsentEvidence
    from infrastructure.repositories.consent_evidence_repository import PostgresConsentEvidenceRepository

    source_url, target_url = backup_databases
    source = Container(source_url)
    migrate(source)
    member = source.customer_club.enroll("09000000001", None, consent=True, request_id=uuid4())
    legacy = source.customer_club.enroll("09000000002", None, consent=True, request_id=uuid4())
    repo = PostgresConsentEvidenceRepository(source.database_provider.session)
    granted = ConsentEvidence(uuid4(), member.member_id, "club_membership", "v1",
                              "granted", datetime.now(UTC), "seller-01", uuid4())
    withdrawn = ConsentEvidence(uuid4(), member.member_id, "club_membership", "v1",
                                "withdrawn", datetime.now(UTC), "seller-01", uuid4())

    def append_history():
        repo.append(granted)
        repo.append(withdrawn)

    source.unit_of_work.run(append_history)
    restore_database(source_url, target_url, tmp_path / "club-consent.dump")
    target = Container(target_url)
    assert target.database_provider.is_ready()
    restored = PostgresConsentEvidenceRepository(target.database_provider.session)
    assert restored.get(granted.evidence_id) == granted
    assert restored.get(withdrawn.evidence_id) == withdrawn
    assert target.customer_club.lookup(member.mobile) == member
    assert target.customer_club.lookup(legacy.mobile) == legacy
    with target.database_provider.session.cursor() as cursor:
        cursor.execute("SELECT count(*) AS n FROM baios_club_consent_evidence")
        assert cursor.fetchone()["n"] == 2
        cursor.execute("SELECT count(*) AS n FROM baios_club_consent_evidence WHERE member_id = %s",
                       (legacy.member_id,))
        assert cursor.fetchone()["n"] == 0
    assert migration_history(target) == migration_history(source)
    migrate(target)
    assert migration_history(target) == migration_history(source)
    assert restored.get(granted.evidence_id) == granted
    assert restored.get(withdrawn.evidence_id) == withdrawn


def tenant_club_source(source_url):
    from infrastructure.tenancy.postgres import create_tenant_schema
    from infrastructure.tenancy.customer_club import create_tenant_club_schema

    source = Container(source_url)
    migrate(source)
    session = source.database_provider.session
    source.unit_of_work.run(lambda: create_tenant_schema(session))
    source.unit_of_work.run(lambda: create_tenant_club_schema(session))
    return source


def test_m85_tenant_withdrawal_survives_restore(backup_databases, tmp_path, monkeypatch):
    from presentation.tenant_club_api import MEMBERS

    source_url, target_url = backup_databases
    source = tenant_club_source(source_url)
    actor = {"id": str(uuid4()), "tenant_id": str(uuid4()), "role": "writer",
             "kind": "user", "token": "synthetic-" + str(uuid4())}
    monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES", json.dumps([actor]))
    headers = {"Authorization": "Bearer " + actor["token"]}
    grant = {"mobile": "09000000061", "consent": True, "policy_version": "sandbox-v1", "operation_id": str(uuid4())}
    with TestClient(create_app(source, enable_tenant_club=True)) as client:
        response = client.post(MEMBERS, json=grant, headers=headers)
        assert response.status_code == 200
        path = MEMBERS + "/" + response.json()["member_id"]
        withdrawal = {"operation_id": str(uuid4())}
        assert client.post(path + "/consent/withdraw", json=withdrawal, headers=headers).status_code == 204
    restore_database(source_url, target_url, tmp_path / "m85-consent.dump")
    target = Container(target_url)
    with TestClient(create_app(target, enable_tenant_club=True)) as client:
        assert client.post(path + "/consent/withdraw", json=withdrawal, headers=headers).status_code == 204
        assert client.post(MEMBERS, json=grant, headers=headers).status_code == 409
        assert client.post(path + "/activities", json={"activity_id": str(uuid4()), "kind": "visit"}, headers=headers).status_code == 403
    with target.database_provider.session.cursor() as cur:
        cur.execute("SELECT decision FROM baios_tenant_club_consent ORDER BY sequence")
        assert [row["decision"] for row in cur.fetchall()] == ["granted", "withdrawn"]


def test_restore_keeps_completed_and_pending_deletions_separate_by_tenant(
    backup_databases, tmp_path,
):
    from application.use_cases.customer_club import CustomerClub, MemberNotFound
    from application.use_cases.tenant_consent import POLICY_VERSION, TenantConsent
    from infrastructure.tenancy.customer_club import (
        PostgresTenantClubRepository, TenantClubOutbox, tenant_club_schema_is_ready,
    )
    from shared.tenant_context import TenantContext

    def lifecycle(container, context):
        repository = PostgresTenantClubRepository(container.database_provider.session, context)
        outbox = TenantClubOutbox(repository.scope, context.tenant_id)
        return TenantConsent(CustomerClub(repository, container.unit_of_work, outbox))

    source_url, target_url = backup_databases
    source = tenant_club_source(source_url)

    # Reuse both the mobile and the operation ID across two businesses.
    mobile, operation = "09000000055", uuid4()
    deleted = TenantContext(uuid4(), uuid4())
    pending = TenantContext(uuid4(), uuid4())
    members = {}
    for context in (deleted, pending):
        service = lifecycle(source, context)
        member = service.enroll(
            mobile, "عضو آزمایشی", consent=True, policy_version=POLICY_VERSION,
            actor_id=context.actor_id, request_id=uuid4(), operation_id=uuid4(),
        )
        members[context.tenant_id] = member
        service.activity(member.member_id, uuid4(), "purchase", request_id=uuid4())
        service.request_deletion(member.member_id, operation, context.actor_id, uuid4())
    completed = lifecycle(source, deleted).execute_deletion(operation, deleted.actor_id, uuid4(), apply=True)

    restore_database(source_url, target_url, tmp_path / "deletion-states.dump")
    target = Container(target_url)
    assert target.database_provider.is_ready(additional_schema_check=tenant_club_schema_is_ready)
    # Inspect storage before replay. Visibility filters alone cannot prove erasure.
    with target.database_provider.session.cursor() as cursor:
        cursor.execute("SELECT tenant_id, member_id, mobile, first_name, anonymized_at FROM baios_tenant_club_members")
        rows = {row["tenant_id"]: row for row in cursor.fetchall()}
    erased_row = rows[deleted.tenant_id]
    assert erased_row["member_id"] == members[deleted.tenant_id].member_id
    assert erased_row["mobile"] is None and erased_row["first_name"] is None
    assert erased_row["anonymized_at"] == completed["anonymized_at"]
    pending_row = rows[pending.tenant_id]
    original = members[pending.tenant_id]
    assert pending_row["member_id"] == original.member_id
    assert pending_row["mobile"] == original.mobile
    assert pending_row["first_name"] == original.first_name
    assert pending_row["anonymized_at"] is None

    erased_club = lifecycle(target, deleted)
    pending_club = lifecycle(target, pending)
    assert erased_club.club.lookup(mobile) is None
    with pytest.raises(MemberNotFound):
        erased_club.history(members[deleted.tenant_id].member_id, limit=10, offset=0)
    replay = erased_club.execute_deletion(operation, deleted.actor_id, uuid4(), apply=True)
    assert replay["already_completed"] is True
    assert replay["completed_at"] == completed["completed_at"]
    assert erased_club.retention_summary()["anonymized_members"] == 1
    assert pending_club.retention_summary()["pending_deletion_requests"] == 1
    assert pending_club.execute_deletion(operation, pending.actor_id, uuid4())["would_anonymize"] is True
    assert pending_club.club.lookup(mobile).member_id == original.member_id
    assert len(pending_club.history(original.member_id, limit=10, offset=0)) == 1
    fresh = erased_club.enroll(
        mobile, "عضو جدید", consent=True, policy_version=POLICY_VERSION,
        actor_id=deleted.actor_id, request_id=uuid4(), operation_id=uuid4(),
    )
    assert fresh.member_id != members[deleted.tenant_id].member_id
    assert erased_club.history(fresh.member_id, limit=10, offset=0) == []


def test_single_consent_withdrawal_survives_restore(backup_databases, tmp_path, monkeypatch):
    from presentation.customer_club_api import MEMBERS_PATH

    source_url, target_url = backup_databases
    source = Container(source_url)
    migrate(source)
    actors = [
        {"id": "seller-01", "kind": "user", "role": "writer", "token": "single-writer"},
        {"id": "owner-01", "kind": "user", "role": "owner", "token": "single-owner"},
    ]
    monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES", json.dumps(actors))
    writer_headers = {"Authorization": "Bearer single-writer"}
    grant = {
        "mobile": "09000000066",
        "consent": True,
        "policy_version": "sandbox-v1",
        "operation_id": str(uuid4()),
    }
    with TestClient(create_app(source)) as client:
        enrolled = client.post(MEMBERS_PATH, json=grant, headers=writer_headers)
        assert enrolled.status_code == 200
        member_id = enrolled.json()["member_id"]
        withdraw_op = {"operation_id": str(uuid4())}
        assert (
            client.post(f"{MEMBERS_PATH}/{member_id}/consent/withdraw", json=withdraw_op, headers=writer_headers).status_code
            == 204
        )

    restore_database(source_url, target_url, tmp_path / "single-consent.dump")
    target = Container(target_url)
    with TestClient(create_app(target)) as client:
        # Replaying withdrawal or original enrollment does not reactivate consent.
        assert (
            client.post(f"{MEMBERS_PATH}/{member_id}/consent/withdraw", json=withdraw_op, headers=writer_headers).status_code
            == 204
        )
        assert client.post(MEMBERS_PATH, json=grant, headers=writer_headers).status_code == 409
        activity = {"activity_id": str(uuid4()), "kind": "visit"}
        assert (
            client.post(f"{MEMBERS_PATH}/{member_id}/activities", json=activity, headers=writer_headers).status_code
            == 403
        )
        # Fresh explicit re-enrollment re-enables activity recording.
        regrant = {**grant, "operation_id": str(uuid4())}
        assert client.post(MEMBERS_PATH, json=regrant, headers=writer_headers).status_code == 200
        assert (
            client.post(f"{MEMBERS_PATH}/{member_id}/activities", json=activity, headers=writer_headers).status_code
            == 200
        )
    with target.database_provider.session.cursor() as cursor:
        cursor.execute(
            "SELECT decision FROM baios_club_consent_evidence WHERE member_id = %s ORDER BY recorded_at",
            (member_id,),
        )
        assert [row["decision"] for row in cursor.fetchall()] == ["granted", "withdrawn", "granted"]


def test_mission_engine_and_outbox_survive_logical_restore(backup_databases, tmp_path):
    from datetime import timedelta

    from application.use_cases.mission_engine import MissionEngineService
    from domains.missions.events import (
        MissionApprovalRequested,
        MissionApproved,
        MissionCompleted,
        MissionEnqueued,
        MissionStarted,
    )
    from domains.missions.mission import MissionRiskLevel, MissionStatus
    from infrastructure.outbox.outbox_processor import OutboxProcessor
    from infrastructure.outbox.postgres_outbox_repository import (
        PostgresOutboxEnvelopeStore,
        PostgresOutboxRepository,
        create_outbox_envelope_schema,
    )
    from infrastructure.tenancy.mission_store import (
        PostgresTenantMissionRepository,
        create_tenant_mission_schema,
    )
    from infrastructure.tenancy.postgres import create_tenant_schema
    from shared.tenant_context import TenantContext

    source_url, target_url = backup_databases
    source = Container(source_url)
    migrate(source)
    source_session = source.database_provider.session
    source.unit_of_work.run(lambda: create_tenant_schema(source_session))
    source.unit_of_work.run(lambda: create_tenant_mission_schema(source_session))
    source.unit_of_work.run(lambda: create_outbox_envelope_schema(source_session))

    base_time = datetime(2026, 12, 7, 16, 0, tzinfo=UTC)
    current = {"now": base_time}

    def tick_source_clock() -> datetime:
        current["now"] = current["now"] + timedelta(seconds=1)
        return current["now"]

    tenant_id, other_tenant_id = uuid4(), uuid4()
    writer_ctx = TenantContext(tenant_id, uuid4())
    approver_ctx = TenantContext(tenant_id, uuid4())
    worker_ctx = TenantContext(tenant_id, uuid4())
    other_ctx = TenantContext(other_tenant_id, uuid4())

    source_outbox = PostgresOutboxRepository(
        source_session, envelope_store=PostgresOutboxEnvelopeStore(source_session)
    )
    src_writer = MissionEngineService(
        PostgresTenantMissionRepository(source_session, writer_ctx),
        source.unit_of_work,
        source_outbox,
        clock=tick_source_clock,
    )
    src_approver = MissionEngineService(
        PostgresTenantMissionRepository(source_session, approver_ctx),
        source.unit_of_work,
        source_outbox,
        clock=tick_source_clock,
    )
    src_worker = MissionEngineService(
        PostgresTenantMissionRepository(source_session, worker_ctx),
        source.unit_of_work,
        source_outbox,
        clock=tick_source_clock,
    )

    parent_id, child_id = uuid4(), uuid4()
    req_enq, req_sub, req_app, req_clm, req_child = (uuid4() for _ in range(5))
    src_writer.enqueue_mission(
        writer_ctx,
        actor_kind="user",
        role="writer",
        mission_id=parent_id,
        mission_key="AG-RESTORE-PARENT",
        title="Parent mission surviving restore",
        agent_level="A2",
        risk_level=MissionRiskLevel.HIGH,
        requires_approval=True,
        request_id=req_enq,
    )
    src_writer.submit_for_approval(
        writer_ctx, actor_kind="user", role="writer", mission_id=parent_id, request_id=req_sub
    )
    src_approver.approve_mission(
        approver_ctx, actor_kind="user", role="owner", mission_id=parent_id, request_id=req_app
    )
    src_worker.claim_mission(
        worker_ctx,
        actor_kind="user",
        role="owner",
        mission_id=parent_id,
        lease_seconds=60,
        request_id=req_clm,
    )
    src_writer.enqueue_mission(
        writer_ctx,
        actor_kind="user",
        role="writer",
        mission_id=child_id,
        mission_key="AG-RESTORE-CHILD",
        title="Dependent child mission",
        agent_level="A1",
        risk_level=MissionRiskLevel.LOW,
        requires_approval=False,
        dependencies=(parent_id,),
        request_id=req_child,
    )

    restore_database(source_url, target_url, tmp_path / "mission-engine.dump")
    target = Container(target_url)
    target_session = target.database_provider.session

    with target_session.cursor() as cursor:
        cursor.execute("SELECT version FROM baios_schema_migrations ORDER BY version")
        assert [row["version"] for row in cursor.fetchall()] == list(range(1, 11))

    current["now"] = base_time + timedelta(seconds=120)
    target_outbox = PostgresOutboxRepository(
        target_session, envelope_store=PostgresOutboxEnvelopeStore(target_session)
    )
    tgt_writer = MissionEngineService(
        PostgresTenantMissionRepository(target_session, writer_ctx),
        target.unit_of_work,
        target_outbox,
        clock=lambda: current["now"],
    )
    tgt_worker = MissionEngineService(
        PostgresTenantMissionRepository(target_session, worker_ctx),
        target.unit_of_work,
        target_outbox,
        clock=lambda: current["now"],
    )
    tgt_other = MissionEngineService(
        PostgresTenantMissionRepository(target_session, other_ctx),
        target.unit_of_work,
        target_outbox,
        clock=lambda: current["now"],
    )

    # Tenant isolation and prior state must survive restore.
    assert tgt_other.get_mission(other_ctx, actor_kind="user", role="reader", mission_id=parent_id) is None
    restored_parent = tgt_writer.get_mission(
        writer_ctx, actor_kind="user", role="reader", mission_id=parent_id
    )
    assert restored_parent is not None
    assert restored_parent.status is MissionStatus.RUNNING
    assert len(tgt_writer.list_checkpoints(writer_ctx, actor_kind="user", role="reader", mission_id=parent_id)) == 4

    # Expired lease recovers after restart/restore, completes, and unlocks child mission.
    req_rec, req_reclaim, req_done, req_child_app, req_child_clm = (uuid4() for _ in range(5))
    recovered = tgt_writer.recover_expired_lease(
        writer_ctx, actor_kind="user", role="owner", mission_id=parent_id, request_id=req_rec
    )
    assert recovered.status is MissionStatus.APPROVED
    tgt_worker.claim_mission(
        worker_ctx, actor_kind="user", role="owner", mission_id=parent_id, request_id=req_reclaim
    )
    completed = tgt_worker.complete_mission(
        worker_ctx,
        actor_kind="user",
        role="owner",
        mission_id=parent_id,
        checkpoint_ref="ckpt-restored-done",
        request_id=req_done,
    )
    assert completed.status is MissionStatus.SUCCEEDED

    tgt_worker.approve_mission(
        worker_ctx, actor_kind="user", role="owner", mission_id=child_id, request_id=req_child_app
    )
    started_child = tgt_worker.claim_mission(
        worker_ctx, actor_kind="user", role="owner", mission_id=child_id, request_id=req_child_clm
    )
    assert started_child.status is MissionStatus.RUNNING

    delivered = []
    for event_cls in (
        MissionEnqueued,
        MissionApprovalRequested,
        MissionApproved,
        MissionStarted,
        MissionCompleted,
    ):
        target.bus.subscribe(event_cls, delivered.append)
    processor = OutboxProcessor(target_outbox, target.dispatcher, unit_of_work=target.unit_of_work)
    assert processor.process_pending() == 10
    assert all(event.version == 1 for event in delivered)
    assert [e.correlation_id for e in delivered[:5]] == [
        str(req_enq),
        str(req_sub),
        str(req_app),
        str(req_clm),
        str(req_child),
    ]
    assert {e.correlation_id for e in delivered[5:]} == {
        str(req_rec),
        str(req_reclaim),
        str(req_done),
        str(req_child_app),
        str(req_child_clm),
    }


def test_mission_schedule_and_runner_survive_logical_restore(backup_databases, tmp_path):
    from datetime import timedelta

    from application.use_cases.mission_engine import MissionEngineService
    from application.use_cases.mission_runner import (
        GovernedMissionRunner,
        MissionSchedulerService,
    )
    from domains.missions.events import (
        MissionApproved,
        MissionCompleted,
        MissionEnqueued,
        MissionStarted,
    )
    from domains.missions.mission import MissionRiskLevel, MissionStatus
    from infrastructure.outbox.outbox_processor import OutboxProcessor
    from infrastructure.outbox.postgres_outbox_repository import (
        PostgresOutboxEnvelopeStore,
        PostgresOutboxRepository,
        create_outbox_envelope_schema,
    )
    from infrastructure.tenancy.mission_store import (
        PostgresTenantMissionRepository,
        PostgresTenantMissionScheduleRepository,
        create_tenant_mission_schema,
    )
    from infrastructure.tenancy.postgres import create_tenant_schema
    from shared.tenant_context import TenantContext

    source_url, target_url = backup_databases
    source = Container(source_url)
    migrate(source)
    source_session = source.database_provider.session
    source.unit_of_work.run(lambda: create_tenant_schema(source_session))
    source.unit_of_work.run(lambda: create_tenant_mission_schema(source_session))
    source.unit_of_work.run(lambda: create_outbox_envelope_schema(source_session))

    base_time = datetime(2026, 12, 7, 19, 0, tzinfo=UTC)
    current = {"now": base_time}

    def tick_clock() -> datetime:
        current["now"] = current["now"] + timedelta(seconds=1)
        return current["now"]

    tenant_id, other_tenant_id = uuid4(), uuid4()
    writer_ctx = TenantContext(tenant_id, uuid4())
    owner_ctx = TenantContext(tenant_id, uuid4())
    other_ctx = TenantContext(other_tenant_id, uuid4())

    src_outbox = PostgresOutboxRepository(
        source_session, envelope_store=PostgresOutboxEnvelopeStore(source_session)
    )
    src_mission_svc = MissionEngineService(
        PostgresTenantMissionRepository(source_session, writer_ctx),
        source.unit_of_work,
        src_outbox,
        clock=tick_clock,
    )
    src_sched_svc = MissionSchedulerService(
        PostgresTenantMissionScheduleRepository(source_session, writer_ctx),
        src_mission_svc,
        source.unit_of_work,
        clock=tick_clock,
    )

    schedule_id = uuid4()
    src_sched_svc.register_schedule(
        writer_ctx,
        actor_kind="user",
        role="writer",
        schedule_id=schedule_id,
        mission_key_prefix="RESTORE-SCHED",
        title="Schedule surviving restore",
        agent_level="A1",
        risk_level=MissionRiskLevel.LOW,
        interval_seconds=60,
        next_run_at=base_time,
        auto_approve_low_risk=True,
    )
    src_dispatched = src_sched_svc.dispatch_due_schedules(
        writer_ctx, actor_kind="user", role="writer", approver_context=owner_ctx
    )
    assert len(src_dispatched) == 1

    restore_database(source_url, target_url, tmp_path / "mission-schedule.dump")
    target = Container(target_url)
    target_session = target.database_provider.session
    current["now"] = base_time + timedelta(seconds=300)

    tgt_outbox = PostgresOutboxRepository(
        target_session, envelope_store=PostgresOutboxEnvelopeStore(target_session)
    )
    tgt_mission_writer = MissionEngineService(
        PostgresTenantMissionRepository(target_session, writer_ctx),
        target.unit_of_work,
        tgt_outbox,
        clock=tick_clock,
    )
    tgt_mission_owner = MissionEngineService(
        PostgresTenantMissionRepository(target_session, owner_ctx),
        target.unit_of_work,
        tgt_outbox,
        clock=tick_clock,
    )
    tgt_sched_svc = MissionSchedulerService(
        PostgresTenantMissionScheduleRepository(target_session, writer_ctx),
        tgt_mission_writer,
        target.unit_of_work,
        clock=tick_clock,
    )
    tgt_other_sched = PostgresTenantMissionScheduleRepository(target_session, other_ctx)

    # Cross-tenant isolation and survived schedule metadata verified after restore.
    assert tgt_other_sched.list_schedules(other_tenant_id) == []
    assert len(tgt_sched_svc.schedule_repository.list_schedules(tenant_id)) == 1

    # Dispatch after 5-minute downtime materializes only one next catch-up mission.
    tgt_dispatched = tgt_sched_svc.dispatch_due_schedules(
        writer_ctx, actor_kind="user", role="writer", approver_context=owner_ctx
    )
    assert len(tgt_dispatched) == 1
    assert tgt_dispatched[0].mission_id != src_dispatched[0].mission_id

    processor = OutboxProcessor(tgt_outbox, target.dispatcher, unit_of_work=target.unit_of_work)
    delivered = []
    for event_cls in (MissionEnqueued, MissionApproved, MissionStarted, MissionCompleted):
        target.bus.subscribe(event_cls, delivered.append)

    runner = GovernedMissionRunner(
        tgt_mission_owner,
        handlers={"RESTORE-SCHED": lambda m, _ctx: f"restored:{m.mission_key}"},
        outbox_processor=processor,
        ai_gateway=target.ai_gateway,
        clock=tick_clock,
    )
    reports = runner.run_ticks(owner_ctx, max_ticks=3, actor_kind="user", role="owner")
    assert [r.status for r in reports] == ["executed_succeeded", "executed_succeeded", "idle"]
    for item in (*src_dispatched, *tgt_dispatched):
        loaded = tgt_mission_owner.get_mission(
            owner_ctx, actor_kind="user", role="reader", mission_id=item.mission_id
        )
        assert loaded is not None
        assert loaded.status is MissionStatus.SUCCEEDED
    assert len(delivered) == 8
    assert all(ev.version == 1 for ev in delivered)


def test_budget_ledger_survives_logical_restore_without_resetting_cap(backup_databases, tmp_path):
    from application.budget_ledger import MISSION_EXECUTION_SCOPE, STATUS_COMMITTED
    from infrastructure.budget_ledger_postgres import PostgresBudgetLedger

    source_url, target_url = backup_databases
    source = Container(source_url)
    migrate(source)
    tenant = uuid4()
    ledger = PostgresBudgetLedger(source.database_provider.session)
    options = dict(tenant_id=tenant, scope=MISSION_EXECUTION_SCOPE, limit=1, window_seconds=3600)
    initial = ledger.reserve(idempotency_key="consumed", **options)
    assert initial is not None
    assert ledger.commit(tenant_id=tenant, scope=MISSION_EXECUTION_SCOPE, idempotency_key="consumed")
    restore_database(source_url, target_url, tmp_path / "budget-ledger.dump")
    target = Container(target_url)
    assert target.database_provider.is_ready()
    restored_ledger = PostgresBudgetLedger(target.database_provider.session)
    restored = restored_ledger.reserve(idempotency_key="consumed", **options)
    assert restored.ledger_id == initial.ledger_id and restored.status == STATUS_COMMITTED
    assert restored.reserved_at == initial.reserved_at and restored.expires_at == initial.expires_at
    assert restored_ledger.reserve(idempotency_key="must-not-reset", **options) is None
    assert migration_history(target) == migration_history(source)


def test_hamadan_continuous_rehearsal(backup_databases, tmp_path, monkeypatch):
    """HMD-01..18 use one synthetic shop across restart and logical restore."""
    from zoneinfo import ZoneInfo

    from application.budget_ledger import AI_CALL_SCOPE, STATUS_COMMITTED
    from core.ai_gateway import AIGatewayPolicy
    from presentation.tenant_club_api import LOOKUP, MEMBERS, RECOMMENDATION, REPORT

    source_url, target_url = backup_databases
    source = tenant_club_source(source_url)
    attempts = []

    class LocalProvider:
        def suggest(self, task, context, *, timeout_seconds):
            attempts.append((task, context))
            raise TimeoutError("synthetic timeout")

    def enable_stub(container):
        # Keep the actual PostgreSQL guard wired by Container. No network provider.
        gateway = container.ai_gateway
        monkeypatch.setattr(gateway, "_provider", LocalProvider())
        monkeypatch.setattr(gateway, "policy", AIGatewayPolicy(
            live_model_enabled=True, max_calls_per_window=1,
        ))

    def check_charge(container, request_id):
        with container.database_provider.session.cursor() as cursor:
            cursor.execute(
                "SELECT tenant_id, request_id, status FROM baios_budget_ledger WHERE scope=%s",
                (AI_CALL_SCOPE,),
            )
            assert cursor.fetchall() == [
                {"tenant_id": hamadan, "request_id": request_id, "status": STATUS_COMMITTED}
            ]

    hamadan = uuid4()
    actors = []

    seller_id = uuid4()

    def actor(shop, role, actor_id=None):
        token = f"synthetic-{uuid4()}"
        actors.append(dict(id=str(actor_id or uuid4()), tenant_id=str(shop), role=role, kind="user", token=token))
        return {"Authorization": f"Bearer {token}"}

    seller = actor(hamadan, "writer", seller_id)
    owner = actor(hamadan, "owner")
    other = actor(uuid4(), "writer")
    monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES", json.dumps(actors))
    day = datetime.now(ZoneInfo("Asia/Tehran")).date().isoformat()
    dates = dict(from_date=day, to_date=day)
    grant = dict(mobile="۰۹۰۰۰۰۰۰۰۶۱", policy_version="sandbox-v1", operation_id=str(uuid4()))
    lookup = {"mobile": "+989000000061"}
    with TestClient(create_app(source, enable_tenant_club=True)) as client:
        assert client.post(MEMBERS, json=grant, headers=seller).status_code == 422
        enrolled = client.post(MEMBERS, json=dict(grant, consent=True), headers=seller)
        assert enrolled.status_code == 200
        member = enrolled.json()["member_id"]
        repeat = dict(grant, **lookup, consent=True, operation_id=str(uuid4()))
        assert client.post(MEMBERS, json=repeat, headers=seller).json()["member_id"] == member
        assert client.post(LOOKUP, json=lookup, headers=seller).json()["member_id"] == member
        assert client.post(LOOKUP, json=lookup, headers=other).status_code == 404
        path = f"{MEMBERS}/{member}"
        params = dict(tenant_id=hamadan, seller_id=seller_id, member_id=member,
                      enroll_request=enrolled.headers["X-Request-ID"])
        expected_times = {params["enroll_request"]: enrolled.json()["joined_at"]}
        for kind in ("purchase", "visit"):
            data = {"kind": kind, "activity_id": str(uuid4())}
            response = client.post(path + "/activities", json=data, headers=seller)
            assert response.status_code == 200
            params[kind + "_id"] = data["activity_id"]
            params[kind + "_request"] = response.headers["X-Request-ID"]
            expected_times[params[kind + "_request"]] = response.json()["recorded_at"]
            assert client.post(path + "/activities", json=data, headers=seller).json() == response.json()
        withdrawal = client.post(path + "/consent/withdraw", json={"operation_id": str(uuid4())}, headers=seller)
        assert withdrawal.status_code == 204
        assert client.post(LOOKUP, json=lookup, headers=seller).status_code == 404
        assert client.get(path + "/activities", headers=seller).status_code == 404
        assert client.post(path + "/activities", json=dict(data, activity_id=str(uuid4())), headers=seller).status_code == 403
        assert client.get(REPORT, params=dates, headers=seller).status_code == 403
        report = client.get(REPORT, params=dates, headers=owner).json()
        assert [report[k] for k in ("new_members", "purchases", "visits", "returning_members")] == [1, 1, 1, 0]
        suggestion = client.get(RECOMMENDATION, params=dates, headers=owner)
        assert suggestion.headers["X-AI-Source"] == "rule_based"
        assert suggestion.json()["reason"]
        enable_stub(source)
        assert client.get(RECOMMENDATION, params=dates, headers=seller).status_code == 403
        assert not attempts
        first = client.get(RECOMMENDATION, params=dates, headers=owner)
        assert first.status_code == 200
        assert first.headers["X-AI-Fallback-Reason"] == "provider_timeout"
        assert first.json() == suggestion.json()
        request_id = UUID(first.headers["X-Request-ID"])
        check_charge(source, request_id)
        (task, context), = attempts
        assert task == "club_follow_up"
        assert set(context) == {
            "from_date", "to_date", "previous_from_date", "previous_to_date",
            "returning_members", "previous_returning_members", "reason",
        }

    def verify_reopened(container):
        # A new process-local counter cannot mask a lost durable charge.
        enable_stub(container)
        with TestClient(create_app(container, enable_tenant_club=True)) as client:
            assert client.get("/health/ready").status_code == 200
            blocked = client.get(RECOMMENDATION, params=dates, headers=owner)
            assert blocked.status_code == 200
            assert blocked.headers["X-AI-Fallback-Reason"] == "budget_exhausted"
            assert blocked.headers["X-AI-Source"] == "rule_based"
            assert blocked.json() == suggestion.json()
            assert len(attempts) == 1
            check_charge(container, request_id)
            assert client.get(REPORT, params=dates, headers=seller).status_code == 403
            assert client.get(REPORT, params=dates, headers=owner).json() == report
            assert client.post(LOOKUP, json=lookup, headers=seller).status_code == 404
            assert client.get(path + "/activities", headers=seller).status_code == 404

    def read_trace(url, phase, **overrides):
        # Use the same read-only query as the operator. Do not print payloads.
        query = Path(__file__).resolve().parents[2] / "deploy/staging/hmd18_trace.sql"
        result = tmp_path / (phase + ".json")
        flags = [f"--set={key}={value}" for key, value in (params | overrides).items()]
        with query.open("rb") as script, result.open("wb") as output:
            run_pg_client("psql", url, "-XqAt", "--set=ON_ERROR_STOP=1", *flags,
                          stdin=script, stdout=output)
        return result.read_text().strip()

    def checked_trace(url, phase):
        text = read_trace(url, phase)
        assert text and text != "INVALID", phase
        rows = json.loads(text)
        assert len(rows) == len(expected_times) == 3
        assert {row[0] for row in rows} == set(expected_times)
        assert len({UUID(row[1]) for row in rows}) == 3
        for request, _, created, _ in rows:
            assert datetime.fromisoformat(created) == datetime.fromisoformat(expected_times[request])
        return rows

    baseline = checked_trace(source_url, "before")
    verify_reopened(Container(source_url))
    assert checked_trace(source_url, "reopened") == baseline
    restore_database(source_url, target_url, tmp_path / "hamadan.dump")
    target = Container(target_url)
    verify_reopened(target)
    assert checked_trace(target_url, "restored") == baseline
    assert read_trace(target_url, "different-seller", seller_id=uuid4()) == "INVALID"
    assert read_trace(target_url, "different-shop", tenant_id=uuid4()) == "INVALID"
    assert read_trace(target_url, "swapped-requests",
                      purchase_request=params["visit_request"],
                      visit_request=params["purchase_request"]) == "INVALID"
