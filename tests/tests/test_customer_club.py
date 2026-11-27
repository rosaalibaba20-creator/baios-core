from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from bootstrap.container import Container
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
        data = {"mobile": "۰۹۰۰۰۰۰۰۰۰۱", "first_name": " نمونه ", "consent": True}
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
