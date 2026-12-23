import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from psycopg import OperationalError
from fastapi.testclient import TestClient

from bootstrap.container import Container
from domains.customer_club.activity import Activity
from domains.customer_club.membership import Member
from presentation.customer_club_api import MEMBERS_PATH
from presentation.http_api import create_app


@pytest.fixture(params=["memory", pytest.param("postgres", marks=pytest.mark.postgres)])
def club_container(request):
    if request.param == "postgres":
        return Container(request.getfixturevalue("postgres_url"))
    return Container(backend="memory")


def test_enrollment_requires_consent_and_reuses_existing_member(club_container, monkeypatch):
    monkeypatch.delenv("BAIOS_SANDBOX_IDENTITIES", raising=False)
    app = create_app(club_container, read_token="club-reader", write_token="club-writer")
    writer = {"Authorization": "Bearer club-writer"}
    with TestClient(app) as client:
        data = {"mobile": "۰۹۰۰۰۰۰۰۰۰۱", "first_name": " نمونه ", "consent": True, "policy_version": "sandbox-v1", "operation_id": str(uuid4())}
        assert client.post(MEMBERS_PATH, json=data).status_code == 401
        assert client.post(MEMBERS_PATH, json=data, headers={"Authorization": "Bearer club-reader"}).status_code == 403
        assert client.post(MEMBERS_PATH, json=dict(data, consent=False), headers=writer).json() == {
            "detail": "membership_consent_required",
        }
        assert client.post(MEMBERS_PATH, json=dict(data, mobile="invalid"), headers=writer).status_code == 422
        first = client.post(MEMBERS_PATH, json=data, headers=writer)
        replay = client.post(MEMBERS_PATH, json=dict(data, mobile="+989000000001"), headers=writer)

    assert first.status_code == replay.status_code == 200
    assert first.json() == replay.json()
    assert first.json()["first_name"] == "نمونه"
    assert "mobile" not in first.json()
    event, = club_container.outbox_repository.get_unprocessed()
    assert event.payload == {"member_id": first.json()["member_id"]}
    assert str(event.request_id) == first.headers["X-Request-ID"]
    assert club_container.outbox_processor.process_pending() == 1


def test_http_requires_explicit_consent_without_creating_member_or_event(club_container, monkeypatch):
    monkeypatch.delenv("BAIOS_SANDBOX_IDENTITIES", raising=False)
    writer = {"Authorization": "Bearer club-writer"}
    app = create_app(club_container, read_token="club-reader", write_token="club-writer")
    data = {"mobile": "09000000001", "first_name": "Synthetic", "policy_version": "sandbox-v1", "operation_id": str(uuid4())}
    audit = club_container.repository_provider.access_audit_repository
    outbox = club_container.outbox_repository
    club = club_container.customer_club

    with TestClient(app) as client:
        for body, detail in (
            (data, "invalid_request"),
            (dict(data, consent=None), "invalid_request"),
            (dict(data, consent=1), "invalid_request"),
            (dict(data, consent="true"), "invalid_request"),
            (dict(data, consent=False), "membership_consent_required"),
        ):
            rejected = client.post(MEMBERS_PATH, json=body, headers=writer)
            assert rejected.status_code == 422
            assert rejected.json() == {"detail": detail}
            record = audit.get_by_request_id(UUID(rejected.headers["X-Request-ID"]))
            assert (record.action, record.decision, record.http_status) == ("club_enroll", "allowed", 422)
            assert club.lookup(data["mobile"]) is None
            assert outbox.get_unprocessed() == []

        accepted = client.post(MEMBERS_PATH, json=dict(data, consent=True), headers=writer)
        assert accepted.status_code == 200
        event, = outbox.get_unprocessed()
        assert str(event.request_id) == accepted.headers["X-Request-ID"]
        assert event.payload == {"member_id": accepted.json()["member_id"]}

        rejected_replay = client.post(
            MEMBERS_PATH, json=dict(data, mobile="+989000000001", consent=False), headers=writer,
        )
        assert rejected_replay.status_code == 422
        assert rejected_replay.json() == {"detail": "membership_consent_required"}
        remaining, = outbox.get_unprocessed()
        assert remaining.message_id == event.message_id
        assert str(remaining.request_id) == accepted.headers["X-Request-ID"]


def test_concurrent_enrollment_commits_one_member_and_one_event(club_container):
    ready = Barrier(2)

    def enroll(mobile):
        ready.wait(timeout=5)
        return club_container.customer_club.enroll(mobile, None, consent=True, request_id=uuid4())

    with ThreadPoolExecutor(max_workers=2) as pool:
        one = pool.submit(enroll, "09000000002")
        two = pool.submit(enroll, "+989000000002")
        assert one.result(timeout=10) == two.result(timeout=10)

    event, = club_container.outbox_repository.get_unprocessed()
    assert event.event_type == "ClubMemberEnrolled"


def test_enrollment_rolls_back_if_outbox_write_fails(club_container, monkeypatch):
    def fail(_message):
        raise RuntimeError("synthetic outbox failure")

    with monkeypatch.context() as patch:
        patch.setattr(club_container.outbox_repository, "save", fail)
        with pytest.raises(RuntimeError, match="synthetic outbox failure"):
            club_container.customer_club.enroll("09000000003", None, consent=True, request_id=uuid4())
    assert club_container.customer_club.repository.get_by_mobile("+989000000003") is None


def test_lookup_activity_history_and_idempotency(club_container, monkeypatch):
    monkeypatch.delenv("BAIOS_SANDBOX_IDENTITIES", raising=False)
    app = create_app(club_container, read_token="club-reader", write_token="club-writer")
    writer = {"Authorization": "Bearer club-writer"}
    reader = {"Authorization": "Bearer club-reader"}
    with TestClient(app) as client:
        member = client.post(MEMBERS_PATH, json={"mobile": "09000000004", "consent": True, "policy_version": "sandbox-v1", "operation_id": str(uuid4())}, headers=writer).json()
        found = client.post(MEMBERS_PATH + "/lookup", json={"mobile": "+۹۸۹۰۰۰۰۰۰۰۰۴"}, headers=reader)
        assert found.json() == member
        history = f"{MEMBERS_PATH}/{member['member_id']}/activities"
        data = {"activity_id": str(uuid4()), "kind": "visit"}
        assert client.post(history, json=data, headers=reader).status_code == 403
        first = client.post(history, json=data, headers=writer)
        repeat = client.post(history, json=data, headers=writer)
        assert first.status_code == repeat.status_code == 200
        assert repeat.json() == first.json()
        assert client.post(history, json=dict(data, kind="purchase"), headers=writer).status_code == 409
        assert client.get(history, headers=reader).json() == [first.json()]
        assert client.get(history).status_code == 401

    events = club_container.outbox_repository.get_unprocessed()
    recorded, = [event for event in events if event.event_type == "ClubActivityRecorded"]
    assert recorded.payload == dict(data, member_id=member["member_id"])
    assert club_container.outbox_processor.process_pending() == 2


def test_concurrent_activity_and_outbox_rollback(club_container, monkeypatch):
    club = club_container.customer_club
    member = club.enroll("09000000005", None, consent=True, request_id=uuid4())
    activity_id = uuid4()

    def fail(_message):
        raise RuntimeError("synthetic outbox failure")

    with monkeypatch.context() as patch:
        patch.setattr(club_container.outbox_repository, "save", fail)
        with pytest.raises(RuntimeError, match="synthetic outbox failure"):
            club.record_activity(member.member_id, activity_id, "purchase", request_id=uuid4())
    assert club.history(member.member_id, limit=50, offset=0) == []

    ready = Barrier(2)

    def record():
        ready.wait(timeout=5)
        return club.record_activity(member.member_id, activity_id, "purchase", request_id=uuid4())

    with ThreadPoolExecutor(max_workers=2) as pool:
        one, two = pool.submit(record), pool.submit(record)
        assert one.result(timeout=10) == two.result(timeout=10)
    events = club_container.outbox_repository.get_unprocessed()
    assert len(events) == 2
    assert len(club.history(member.member_id, limit=50, offset=0)) == 1


def test_owner_report_counts_unique_returning_members_and_tehran_dates(
    club_container, monkeypatch,
):
    monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES", json.dumps([
        {"id": "seller", "kind": "user", "role": "writer", "token": "club-writer"},
        {"id": "store-owner", "kind": "user", "role": "owner", "token": "club-owner"},
    ]))
    starts = "2026-11-19T20:30:00+00:00"
    ends = "2026-11-20T20:30:00+00:00"
    repo = club_container.customer_club.repository
    members = [
        Member(uuid4(), f"+98900000000{number}", None, datetime.fromisoformat(joined))
        for number, joined in enumerate(("2026-11-17T08:00:00+00:00", starts, ends, starts), start=1)
    ]

    def seed():
        for member in members:
            repo.insert_member(member)
        for member, when, kind in (
            (members[0], "2026-11-19T20:29:59+00:00", "visit"),
            (members[0], starts, "purchase"),
            (members[0], "2026-11-20T08:00:00+00:00", "visit"),
            (members[1], "2026-11-20T09:00:00+00:00", "visit"),
            (members[1], "2026-11-20T10:00:00+00:00", "purchase"),
            (members[2], ends, "purchase"),
            (members[3], "2026-11-20T11:00:00+00:00", "visit"),
        ):
            repo.insert_activity(Activity(uuid4(), member.member_id, kind, datetime.fromisoformat(when)))

    club_container.unit_of_work.run(seed)
    path = "/v1/customer-club/report"
    params = {"from_date": "2026-11-20", "to_date": "2026-11-20"}
    with TestClient(create_app(club_container)) as client:
        assert client.get(path, params=params).status_code == 401
        assert client.get(path, params=params, headers={"Authorization": "Bearer club-writer"}).status_code == 403
        owner = {"Authorization": "Bearer club-owner"}
        assert client.get("/v1/contracts", params={"contract_id": "example"}, headers=owner).status_code == 403
        report = client.get(path, params=params, headers=owner)
        assert report.status_code == 200
        assert report.json() == dict(params, new_members=2, purchases=2, visits=3, returning_members=1)
        assert client.get(path, params=dict(params, to_date="2026-11-19"), headers=owner).status_code == 422


def test_customer_club_page_serves_persian_interface_and_private_api(monkeypatch):
    monkeypatch.delenv("BAIOS_SANDBOX_IDENTITIES", raising=False)
    app = create_app(Container(backend="memory"), read_token="club-reader", write_token="club-writer")
    with TestClient(app) as client:
        page = client.get("/customer-club")
        assert page.status_code == 200
        assert 'lang="fa" dir="rtl"' in page.text
        assert 'id="consent"' in page.text
        assert "club-writer" not in page.text
        assert page.headers["Cache-Control"] == "no-store"
        assert "connect-src 'self'" in page.headers["Content-Security-Policy"]
        for name in ("style.css", "club.js"):
            assert client.get(f"/customer-club/assets/{name}").status_code == 200
        assert client.post(MEMBERS_PATH + "/lookup", json={"mobile": "09000000009"}).status_code == 401


def test_owner_recommendation_compares_activity_and_audits_access(club_container, monkeypatch):
    monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES", json.dumps([
        {"id": "seller", "kind": "user", "role": "writer", "token": "club-writer"},
        {"id": "store-owner", "kind": "user", "role": "owner", "token": "club-owner"},
    ]))
    repo = club_container.customer_club.repository
    first = Member(uuid4(), "+989000000001", None, datetime.fromisoformat("2026-11-18T08:00:00+00:00"))
    second = Member(uuid4(), "+989000000002", None, first.joined_at)

    def seed():
        for member in first, second:
            repo.insert_member(member)
        for member, when in (
            (first, "2026-11-18T09:00:00+00:00"),
            (first, "2026-11-19T20:29:59+00:00"),
            (second, "2026-11-19T20:30:00+00:00"),
            (first, "2026-11-20T20:30:00+00:00"),
        ):
            repo.insert_activity(Activity(uuid4(), member.member_id, "visit", datetime.fromisoformat(when)))

    club_container.unit_of_work.run(seed)
    api = "/v1/customer-club/recommendation"
    owner = {"Authorization": "Bearer club-owner"}
    date_params = {"from_date": "2026-11-20", "to_date": "2026-11-20"}
    expected = dict(
        date_params, previous_from_date="2026-11-19", previous_to_date="2026-11-19",
        returning_members=0, previous_returning_members=1, reason="fewer_returning_members",
    )
    with TestClient(create_app(club_container)) as client:
        assert client.get(api, params=date_params).status_code == 401
        seller = client.get(api, params=date_params, headers={"Authorization": "Bearer club-writer"})
        assert seller.status_code == 403
        responses = {}
        for day, reason in (
            ("19", "no_decline_in_returning_members"),
            ("20", "fewer_returning_members"),
            ("22", "insufficient_activity"),
        ):
            value = f"2026-11-{day}"
            response = client.get(api, params={"from_date": value, "to_date": value}, headers=owner)
            assert response.status_code == 200
            assert response.json()["reason"] == reason
            responses[day] = response
        assert responses["20"].json() == expected
        assert client.get(api, params=dict(date_params, to_date="2026-11-19"), headers=owner).status_code == 422
        assert client.get(
            api, params={"from_date": "0001-01-01", "to_date": "0001-01-01"}, headers=owner,
        ).status_code == 422

        def report_unavailable(*_args):
            raise OperationalError("synthetic report failure")

        monkeypatch.setattr(club_container.customer_club, "reports", report_unavailable)
        failed = client.get(api, params=date_params, headers=owner)
        assert failed.status_code == 503
        assert failed.json() == {"detail": "database_unavailable"}

    audit = club_container.repository_provider.access_audit_repository
    for response, decision, http_status in (
        (seller, "forbidden", None), (responses["20"], "allowed", 200), (failed, "allowed", 503),
    ):
        record = audit.get_by_request_id(UUID(response.headers["X-Request-ID"]))
        assert (record.action, record.decision, record.http_status) == (
            "club_recommendation", decision, http_status,
        )
    assert club_container.outbox_repository.get_unprocessed() == []


def test_shared_activity_requires_active_uow(club_container):
    club=club_container.customer_club
    run=club_container.unit_of_work.run
    member=club.enroll("09000000991",None,consent=True,request_id=uuid4()).member_id
    activity,request=uuid4(),uuid4()
    def record():
        return club.record_activity_in_transaction(member,activity,"visit",request_id=request)
    with pytest.raises(RuntimeError,match="Active unit of work required"):
        record()
    assert club.history(member,limit=10,offset=0)==[]
    def abort():
        record()
        raise RuntimeError("rollback")
    with pytest.raises(RuntimeError,match="rollback"):
        run(abort)
    assert club.history(member,limit=10,offset=0)==[]
    stored,event=run(record)
    assert event is not None
    repeated,replayed=run(record)
    assert repeated==stored and replayed is None
    events=[e for e in club_container.outbox_repository.get_unprocessed()
            if e.event_type=="ClubActivityRecorded"]
    assert len(events)==1 and events[0].request_id==request


def test_withdrawal_hides_member_history_and_stale_grant(club_container, monkeypatch):
    monkeypatch.delenv("BAIOS_SANDBOX_IDENTITIES", raising=False)
    app = create_app(club_container, read_token="club-reader", write_token="club-writer")
    grant = dict(mobile="09000000051", first_name="آزمایشی", consent=True,
                 policy_version="sandbox-v1", operation_id=str(uuid4()))
    with TestClient(app, headers={"Authorization": "Bearer club-writer"}) as client:
        enrolled = client.post(MEMBERS_PATH, json=grant)
        path = MEMBERS_PATH + "/" + enrolled.json()["member_id"]
        lookup = MEMBERS_PATH + "/lookup"
        number = {"mobile": grant["mobile"]}
        activity = {"activity_id": str(uuid4()), "kind": "visit"}
        assert client.post(path + "/activities", json=activity).status_code == 200
        assert client.post(lookup, json=number).status_code == 200
        assert len(client.get(path + "/activities").json()) == 1
        assert client.post(path + "/consent/withdraw", json={"operation_id": str(uuid4())}).status_code == 204
        assert client.post(lookup, json=number).status_code == 404
        assert client.get(path + "/activities").status_code == 404
        assert client.post(MEMBERS_PATH, json=grant).status_code == 409
        assert client.post(path + "/activities", json=activity).status_code == 403
        fresh = dict(grant, operation_id=str(uuid4()))
        assert client.post(MEMBERS_PATH, json=fresh).status_code == 200
        assert client.post(lookup, json=number).status_code == 200


def test_single_period_repository_report_stays_compatible_with_multi_period(club_container):
    from datetime import UTC, date, timedelta

    club = club_container.customer_club
    repo = club.repository
    start = datetime(2026, 11, 19, 20, 30, tzinfo=UTC)
    end = start + timedelta(days=1)
    member = Member(uuid4(), "+989000000009", None, start - timedelta(seconds=1))

    def seed():
        repo.insert_member(member)
        repo.insert_activity(Activity(uuid4(), member.member_id, "visit", start - timedelta(seconds=1)))
        repo.insert_activity(Activity(uuid4(), member.member_id, "purchase", start))
        repo.insert_activity(Activity(uuid4(), member.member_id, "visit", end))

    club_container.unit_of_work.run(seed)
    selected = repo.report(start, end)
    before, again, after = repo.reports((start - timedelta(days=1), start), (start, end), (end, end + timedelta(days=1)))
    assert selected == again == club.report(date(2026, 11, 20), date(2026, 11, 20))
    assert (selected.new_members, selected.purchases, selected.visits, selected.returning_members) == (0, 1, 0, 1)
    assert (before.new_members, before.visits, before.returning_members) == (1, 1, 0)
    assert (after.new_members, after.visits, after.returning_members) == (0, 1, 1)


def test_memory_recommendation_keeps_one_snapshot_when_a_write_lands_between_reads(monkeypatch):
    from contextlib import contextmanager
    from datetime import date

    from application.use_cases.recommend_club_follow_up import recommend_club_follow_up

    club = Container(backend="memory").customer_club
    repo = club.repository
    member = Member(uuid4(), "+989000000009", None, datetime.fromisoformat("2026-11-18T08:00:00+00:00"))
    repo.insert_member(member)
    repo.insert_activity(Activity(
        uuid4(), member.member_id, "visit", datetime.fromisoformat("2026-11-20T08:00:00+00:00"),
    ))
    previous_activity = Activity(
        uuid4(), member.member_id, "purchase", datetime.fromisoformat("2026-11-19T08:00:00+00:00"),
    )
    table = repo.store.table
    snapshots = 0

    @contextmanager
    def table_with_write_after_snapshot(name):
        nonlocal snapshots
        with table(name) as rows:
            yield rows
        if name == "club_members":
            snapshots += 1
            if snapshots == 1:
                assert repo.insert_activity(previous_activity)[0]

    day = date(2026, 11, 20)
    with monkeypatch.context() as patch:
        patch.setattr(repo.store, "table", table_with_write_after_snapshot)
        before = recommend_club_follow_up(club, day, day)
    after = recommend_club_follow_up(club, day, day)

    assert before.reason == "insufficient_activity"
    assert (before.returning_members, before.previous_returning_members) == (0, 0)
    assert snapshots == 1
    assert after.reason == "no_decline_in_returning_members"
    assert (after.returning_members, after.previous_returning_members) == (1, 0)


@pytest.mark.postgres
def test_owner_recommendation_uses_one_snapshot_during_concurrent_registration(postgres_url, monkeypatch):
    from contextlib import contextmanager
    from datetime import date

    from application.use_cases.recommend_club_follow_up import recommend_club_follow_up

    reader = Container(postgres_url)
    writer = Container(postgres_url).customer_club.repository
    member = Member(uuid4(), "+989000000009", None, datetime.fromisoformat("2026-11-18T08:00:00+00:00"))
    writer.insert_member(member)
    writer.insert_activity(Activity(
        uuid4(), member.member_id, "visit", datetime.fromisoformat("2026-11-20T08:00:00+00:00"),
    ))
    previous_activity = Activity(
        uuid4(), member.member_id, "purchase", datetime.fromisoformat("2026-11-19T08:00:00+00:00"),
    )
    session = reader.customer_club.repository.session
    open_cursor = session.cursor
    reads = 0

    @contextmanager
    def cursor_with_concurrent_commit():
        nonlocal reads
        with open_cursor() as cursor:
            yield cursor
        reads += 1
        if reads == 1:
            assert writer.insert_activity(previous_activity)[0]

    day = date(2026, 11, 20)
    with monkeypatch.context() as patch:
        patch.setattr(session, "cursor", cursor_with_concurrent_commit)
        before = recommend_club_follow_up(reader.customer_club, day, day)
    after = recommend_club_follow_up(reader.customer_club, day, day)

    assert before.reason == "insufficient_activity"
    assert reads == 1
    assert (after.returning_members, after.previous_returning_members) == (1, 0)
    assert after.reason == "no_decline_in_returning_members"
