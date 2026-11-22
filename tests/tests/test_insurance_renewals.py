import json
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from psycopg import OperationalError

from application.use_cases import insurance_renewals
from bootstrap.container import Container
from bootstrap.postgres_cli import main as postgres_cli
from domains.insurance.policy import Policy
from domains.insurance.renewal_follow_up_recorded import RenewalFollowUpRecorded
from presentation.http_api import create_app


REGISTER = "/v1/insurance/policies"
DAILY = "/v1/insurance/renewals"
TODAY = date(2026, 11, 21)
NOW = datetime(2026, 11, 20, 21, 0, tzinfo=UTC)
USER = {"Authorization": "Bearer synthetic-user"}
SERVICE = {"Authorization": "Bearer synthetic-service"}
READER = {"Authorization": "Bearer synthetic-reader"}


@pytest.fixture(autouse=True)
def fixed_pilot_clock(monkeypatch):
    current = NOW

    def move_to(instant):
        nonlocal current
        current = instant

    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return current.astimezone(tz)

    monkeypatch.setattr(insurance_renewals, "datetime", FixedDateTime)
    monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES", json.dumps([
        {"id": "operator", "kind": "user", "role": "writer", "token": "synthetic-user"},
        {"id": "importer", "kind": "service", "role": "writer", "token": "synthetic-service"},
        {"id": "reader", "kind": "user", "role": "reader", "token": "synthetic-reader"},
    ]))
    return move_to


@pytest.fixture(params=["memory", pytest.param("postgres", marks=pytest.mark.postgres)])
def backend(request):
    if request.param == "postgres":
        url = request.getfixturevalue("postgres_url")
        return lambda: Container(url)
    container = Container(backend="memory")
    return lambda: container


def policy_body(policy_id, *, starts=-10, ends=1):
    return {
        "policy_id": policy_id,
        "start_date": (TODAY + timedelta(days=starts)).isoformat(),
        "end_date": (TODAY + timedelta(days=ends)).isoformat(),
    }


def test_daily_renewals_requires_human_confirmation_and_records_one_event(backend):
    first = backend()
    with TestClient(create_app(first)) as client:
        assert client.get(DAILY).status_code == 401
        assert client.get(DAILY, headers=READER).json()["followed_up_percentage"] is None
        for policy in (
            policy_body("THIRTY", ends=30),
            policy_body("TODAY", ends=0),
            policy_body("LATER", ends=31),
            policy_body("EXPIRED", ends=-1),
            policy_body("FUTURE", starts=1, ends=10),
        ):
            assert client.post(REGISTER, json=policy, headers=SERVICE).status_code == 200
        assert client.post(REGISTER, json=policy_body("TODAY"), headers=SERVICE).status_code == 409
        assert client.post(
            REGISTER, json=policy_body("INVALID", starts=2, ends=1), headers=SERVICE,
        ).status_code == 422
        due = client.get(DAILY, headers=READER).json()
        assert due["as_of"] == TODAY.isoformat()
        assert due["due_count"] == 2
        assert due["followed_up_count"] == 0
        assert due["followed_up_percentage"] == 0
        assert [(p["policy_id"], p["days_until_expiry"]) for p in due["policies"]] == [
            ("TODAY", 0), ("THIRTY", 30),
        ]
        assert due["policies"][0]["recommendation"] == "review_renewal"
        assert due["policies"][0]["reason"] == "within_renewal_window"
        assert first.outbox_repository.get_unprocessed() == []

        confirmation = DAILY + "/TODAY/follow-up"
        for headers in (READER, SERVICE):
            assert client.post(confirmation, headers=headers).status_code == 403
        assert client.post(DAILY + "/MISSING/follow-up", headers=USER).status_code == 404
        not_due = client.post(DAILY + "/LATER/follow-up", headers=USER)
        assert not_due.status_code == 409
        assert not_due.json() == {"detail": "renewal_not_due"}
        response = client.post(confirmation, headers=USER)
        assert response.status_code == 200
        assert datetime.fromisoformat(response.json()["followed_up_at"]) == NOW
        assert response.json()["followed_up_by"] == "operator"

    fresh = backend()
    with TestClient(create_app(fresh)) as client:
        replay = client.post(confirmation, headers=USER)
        assert replay.json() == response.json()
        assert client.post(
            REGISTER, json=policy_body("TODAY", ends=0), headers=SERVICE,
        ).json() == response.json()
        due = client.get(DAILY, headers=READER).json()
        assert due["followed_up_count"] == 1
        assert due["followed_up_percentage"] == 50
        assert due["policies"][0]["recommendation"] is None

    request_id = UUID(response.headers["X-Request-ID"])
    audit = fresh.repository_provider.access_audit_repository.get_by_request_id(request_id)
    assert (audit.action, audit.actor_id, audit.actor_kind, audit.http_status) == (
        "renewal_confirm", "operator", "user", 200,
    )
    message, = fresh.outbox_repository.get_unprocessed()
    assert message.request_id == request_id
    assert message.event_type == RenewalFollowUpRecorded.event_type
    received = []
    fresh.event_bus.subscribe(RenewalFollowUpRecorded, received.append)
    assert fresh.outbox_processor.process_pending() == 1
    assert fresh.outbox_processor.process_pending() == 0
    delivered, = received
    assert (delivered.policy_id, delivered.event_id) == ("TODAY", message.message_id)


def test_failed_outbox_rolls_back_confirmation_and_allows_retry(backend, monkeypatch):
    container = backend()
    container.insurance_renewals.register(Policy("ROLLBACK", TODAY, TODAY))

    def fail(_message):
        raise OperationalError("synthetic failure")

    with TestClient(create_app(container)) as client:
        with monkeypatch.context() as patch:
            patch.setattr(container.outbox_repository, "save", fail)
            response = client.post(DAILY + "/ROLLBACK/follow-up", headers=USER)
        assert response.status_code == 503
        assert backend().insurance_renewals.daily()[1][0].followed_up_at is None
        assert backend().outbox_repository.get_unprocessed() == []
        assert client.post(DAILY + "/ROLLBACK/follow-up", headers=USER).status_code == 200

    message, = backend().outbox_repository.get_unprocessed()
    assert message.payload == {"policy_id": "ROLLBACK"}


@pytest.mark.postgres
def test_commit_failure_keeps_insurance_confirmation_retriable_and_audited(postgres_url):
    container = Container(postgres_url)
    confirmation = DAILY + "/COMMIT-ROLLBACK/follow-up"
    with TestClient(create_app(container)) as client:
        registered = client.post(REGISTER, json=policy_body("COMMIT-ROLLBACK"), headers=SERVICE)
        assert registered.status_code == 200

        # The empty reference table forces the Outbox write to fail only at commit.
        with container.database_provider.session.cursor() as cursor:
            cursor.execute("CREATE TABLE accepted_outbox_requests (id uuid PRIMARY KEY)")
            cursor.execute(
                """
                ALTER TABLE baios_outbox ADD CONSTRAINT test_outbox_request_fk
                FOREIGN KEY (request_id) REFERENCES accepted_outbox_requests (id)
                DEFERRABLE INITIALLY DEFERRED
                """
            )
        failed = client.post(confirmation, headers=USER)
        assert failed.status_code == 503
        assert failed.json() == {"detail": "database_unavailable"}

    fresh = Container(postgres_url)
    audit_repository = fresh.repository_provider.access_audit_repository
    failed_id = UUID(failed.headers["X-Request-ID"])
    audit = audit_repository.get_by_request_id(failed_id)
    assert (audit.action, audit.actor_id, audit.decision, audit.http_status) == (
        "renewal_confirm", "operator", "allowed", 503,
    )
    assert fresh.outbox_repository.trace_request(failed_id) == []

    with TestClient(create_app(fresh)) as client:
        daily = client.get(DAILY, headers=READER).json()
        assert daily["followed_up_count"] == 0
        assert daily["policies"][0]["followed_up_by"] is None

        with fresh.database_provider.session.cursor() as cursor:
            cursor.execute("ALTER TABLE baios_outbox DROP CONSTRAINT test_outbox_request_fk")
        retried = client.post(confirmation, headers=USER)
        assert retried.status_code == 200
        assert retried.json()["followed_up_by"] == "operator"
        replayed = client.post(confirmation, headers=USER)
        assert replayed.status_code == 200
        assert replayed.json() == retried.json()

    retry_id = UUID(retried.headers["X-Request-ID"])
    replay_id = UUID(replayed.headers["X-Request-ID"])
    assert len({failed_id, retry_id, replay_id}) == 3
    assert audit_repository.get_by_request_id(retry_id).http_status == 200
    assert audit_repository.get_by_request_id(replay_id).http_status == 200
    assert fresh.outbox_repository.trace_request(failed_id) == []
    assert fresh.outbox_repository.trace_request(replay_id) == []
    message, = fresh.outbox_repository.get_unprocessed()
    assert (message.request_id, message.event_type, message.payload) == (
        retry_id, RenewalFollowUpRecorded.event_type, {"policy_id": "COMMIT-ROLLBACK"},
    )


@pytest.mark.postgres
def test_concurrent_human_confirmations_keep_first_actor_and_one_outbox_message(postgres_url):
    container = Container(postgres_url)
    container.insurance_renewals.register(Policy("RACE", TODAY, TODAY))
    start = Barrier(2)

    def confirm(actor_id, request_id):
        start.wait(timeout=5)
        return Container(postgres_url).insurance_renewals.confirm(
            "RACE", actor_id=actor_id, request_id=request_id,
        )

    request_ids = {"operator-a": uuid4(), "operator-b": uuid4()}
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(confirm, actor, request_id) for actor, request_id in request_ids.items()]
        first, second = [job.result(timeout=10) for job in jobs]
    assert first == second
    message, = container.outbox_repository.get_unprocessed()
    assert message.request_id == request_ids[first.followed_up_by]


def test_renewal_metrics_counts_a_closed_expiry_cohort_in_tehran(backend):
    first = backend()
    start, end = TODAY - timedelta(days=2), TODAY - timedelta(days=1)
    boundary = datetime(2026, 11, 20, 20, 30, tzinfo=UTC)
    entries = (
        ("BEFORE-RANGE", start - timedelta(days=1), boundary - timedelta(days=2)),
        ("FIRST-DAY", start, boundary - timedelta(days=1, seconds=1)),
        ("LAST-DAY", end, boundary - timedelta(seconds=1)),
        ("AFTER-MIDNIGHT", end, boundary),
        ("NO-FOLLOW-UP", end, None),
        ("STILL-ACTIVE", TODAY, None),
    )
    repository = first.repository_provider.insurance_policy_repository
    for policy_id, expiry, confirmed_at in entries:
        policy = first.insurance_renewals.register(Policy(policy_id, expiry - timedelta(days=3), expiry))
        if confirmed_at is not None:
            repository.save_follow_up(
                replace(policy, followed_up_at=confirmed_at, followed_up_by="operator"),
            )

    fresh = backend()
    path = DAILY + "/metrics"
    params = {"from_date": start.isoformat(), "to_date": end.isoformat()}
    with TestClient(create_app(fresh)) as client:
        assert client.get(path, params=params).status_code == 401
        response = client.get(path, params=params, headers=READER)
        assert response.status_code == 200
        assert response.json() == {
            **params,
            "expired_count": 4,
            "followed_up_on_time_count": 2,
            "followed_up_percentage": 50,
        }

        empty_day = (start - timedelta(days=2)).isoformat()
        empty = client.get(
            path, params={"from_date": empty_day, "to_date": empty_day}, headers=READER,
        )
        assert empty.status_code == 200
        assert empty.json() == {
            "from_date": empty_day,
            "to_date": empty_day,
            "expired_count": 0,
            "followed_up_on_time_count": 0,
            "followed_up_percentage": None,
        }
        for invalid in (
            {"from_date": end.isoformat(), "to_date": start.isoformat()},
            {"from_date": start.isoformat(), "to_date": TODAY.isoformat()},
        ):
            denied = client.get(path, params=invalid, headers=READER)
            assert denied.status_code == 422
            assert denied.json() == {"detail": "invalid_renewal_metrics_period"}

    assert fresh.outbox_repository.get_unprocessed() == []
    audit = fresh.repository_provider.access_audit_repository.get_by_request_id(
        UUID(response.headers["X-Request-ID"]),
    )
    assert (audit.action, audit.actor_id, audit.http_status) == ("renewals_metrics", "reader", 200)


def test_confirmed_policy_counts_in_metrics_after_tehran_day_closes(backend, fixed_pilot_clock):
    with TestClient(create_app(backend())) as client:
        for policy_id in ("FOLLOWED", "MISSED"):
            assert client.post(
                REGISTER, json=policy_body(policy_id, ends=0), headers=SERVICE,
            ).status_code == 200
        confirmation = client.post(DAILY + "/FOLLOWED/follow-up", headers=USER)
        assert confirmation.status_code == 200

    # Advance to exactly midnight in Tehran, when the expiry cohort first closes.
    fixed_pilot_clock(datetime(2026, 11, 21, 20, 30, tzinfo=UTC))
    fresh = backend()
    with TestClient(create_app(fresh)) as client:
        assert client.get(DAILY, headers=READER).json()["policies"] == []
        report = client.get(
            DAILY + "/metrics",
            params={"from_date": TODAY.isoformat(), "to_date": TODAY.isoformat()},
            headers=READER,
        )
        assert report.status_code == 200
        assert report.json() == {
            "from_date": TODAY.isoformat(),
            "to_date": TODAY.isoformat(),
            "expired_count": 2,
            "followed_up_on_time_count": 1,
            "followed_up_percentage": 50,
        }

    message, = fresh.outbox_repository.get_unprocessed()
    assert message.request_id == UUID(confirmation.headers["X-Request-ID"])
    audit = fresh.repository_provider.access_audit_repository.get_by_request_id(
        UUID(report.headers["X-Request-ID"]),
    )
    assert (audit.action, audit.actor_id, audit.http_status) == ("renewals_metrics", "reader", 200)


@pytest.mark.postgres
def test_operator_can_rehearse_insurance_pilot_from_http_to_cli(
    postgres_url, fixed_pilot_clock, monkeypatch, capsys,
):
    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)
    with TestClient(create_app(Container(postgres_url))) as client:
        for policy_id in ("REHEARSAL-FOLLOWED", "REHEARSAL-MISSED"):
            assert client.post(
                REGISTER, json=policy_body(policy_id, ends=0), headers=SERVICE,
            ).status_code == 200
        queue = client.get(DAILY, headers=READER)
        assert queue.status_code == 200
        assert queue.json()["due_count"] == 2
        path = DAILY + "/REHEARSAL-FOLLOWED/follow-up"
        denied = client.post(path, headers=SERVICE)
        assert denied.status_code == 403
        confirmed = client.post(path, headers=USER)
        assert confirmed.status_code == 200
        replay = client.post(path, headers=USER)
        assert replay.json() == confirmed.json()

    def run_cli(*args):
        monkeypatch.setattr(sys, "argv", ["postgres_cli", *args])
        postgres_cli()
        captured = capsys.readouterr()
        assert captured.err == ""
        return json.loads(captured.out)

    denied_id = denied.headers["X-Request-ID"]
    approved_id = confirmed.headers["X-Request-ID"]
    trace = run_cli("outbox-trace", "--request-id", approved_id)
    message, = trace
    assert message == {
        "message_id": message["message_id"], "processed": False,
        "dead_letter": False, "attempt_count": 0,
    }
    for request_id in (denied_id, replay.headers["X-Request-ID"]):
        assert run_cli("outbox-trace", "--request-id", request_id) == []
    assert run_cli("audit-trace", "--request-id", approved_id) == {
        "action": "renewal_confirm", "decision": "allowed", "http_status": 200,
    }
    assert run_cli("audit-trace", "--request-id", denied_id) == {
        "action": "renewal_confirm", "decision": "forbidden", "http_status": None,
    }
    assert run_cli("process-outbox", "--json") == {
        "selected": 1, "delivered": 1, "not_delivered": 0,
    }
    assert run_cli("outbox-trace", "--request-id", approved_id) == [
        {**message, "processed": True, "attempt_count": 1},
    ]

    fixed_pilot_clock(datetime(2026, 11, 21, 20, 30, tzinfo=UTC))
    period = {"from_date": TODAY.isoformat(), "to_date": TODAY.isoformat()}
    with TestClient(create_app(Container(postgres_url))) as client:
        report = client.get(DAILY + "/metrics", params=period, headers=READER)
    assert report.status_code == 200
    assert report.json() == {
        **period, "expired_count": 2, "followed_up_on_time_count": 1,
        "followed_up_percentage": 50,
    }
