"""Integration tests using the real Core PostgreSQL session and Outbox worker."""
from uuid import uuid4
import pytest

from bootstrap.container import Container
from domains.customer_club.events import ClubActivityRecorded
from infrastructure.outcome_projection import OutcomeProjection
from infrastructure.outbox.outbox_message import OutboxMessage

pytestmark = pytest.mark.postgres


@pytest.fixture
def sandbox(postgres_url):
    core = Container(postgres_url)
    projection = OutcomeProjection(core.database_provider.session, uuid4())
    core.unit_of_work.run(projection.initialize_sandbox)
    return core, projection


def event(kind="purchase"):
    return ClubActivityRecorded(uuid4(), uuid4(), kind, event_id=str(uuid4()), occurred_at=None)


def enqueue(core, e):
    core.unit_of_work.run(lambda: core.outbox_repository.save(OutboxMessage.from_event(e)))


def test_real_customer_club_outbox(sandbox):
    core, p = sandbox
    core.bus.subscribe(ClubActivityRecorded, p.consume)
    member = core.customer_club.enroll("09120000001", None, consent=True, request_id=uuid4())
    activity_id = uuid4()
    core.customer_club.record_activity(member.member_id, activity_id, "purchase", request_id=uuid4())
    core.customer_club.record_activity(member.member_id, activity_id, "purchase", request_id=uuid4())
    core.outbox_processor.process_pending()
    assert p.coverage() == {"activities": 1, "purchases": 1, "economic_status": "INCONCLUSIVE",
                            "incremental_net_profit": None}
    core.outbox_processor.process_pending()
    assert p.coverage()["activities"] == 1


def test_failure_rolls_back_projection_then_real_outbox_retries(sandbox):
    core, p = sandbox
    e = event()
    calls = []
    def handler(ev):
        p.consume(ev)
        calls.append(ev.event_id)
        if len(calls) == 1:
            raise RuntimeError("injected sandbox fault")
    core.bus.subscribe(ClubActivityRecorded, handler)
    enqueue(core, e)
    assert not core.outbox_processor.process_message(e.event_id)
    assert p.coverage()["activities"] == 0
    failed = core.outbox_repository.get_by_id(e.event_id)
    assert failed.attempt_count == 1
    assert not failed.processed
    assert core.outbox_processor.process_message(e.event_id)
    assert p.coverage()["activities"] == 1
    assert core.outbox_repository.get_by_id(e.event_id).processed
    assert not core.outbox_processor.process_message(e.event_id)
    assert p.coverage()["activities"] == 1


def test_projection_replay_after_restart_and_conflict(sandbox, postgres_url):
    core, p = sandbox
    e = event()
    assert core.unit_of_work.run(lambda: p.consume(e))
    restarted = Container(postgres_url)
    p2 = OutcomeProjection(restarted.database_provider.session, p.tenant_id)
    assert not restarted.unit_of_work.run(lambda: p2.consume(e))
    conflicting = ClubActivityRecorded(e.member_id,e.activity_id,"visit",
        event_id=e.event_id,occurred_at=e.occurred_at)
    with pytest.raises(ValueError):
        restarted.unit_of_work.run(lambda: p2.consume(conflicting))
    assert p2.coverage()["purchases"] == 1


def test_scope_and_transaction_gate(sandbox):
    core, p = sandbox
    other = OutcomeProjection(core.database_provider.session, uuid4())
    e = event("visit")
    with pytest.raises(RuntimeError):
        p.consume(e)
    core.unit_of_work.run(lambda: p.consume(e))
    assert p.coverage()["activities"] == 1
    assert other.coverage()["activities"] == 0
    core.unit_of_work.run(lambda: other.consume(e))
    assert other.coverage()["activities"] == 1
    assert p.coverage()["purchases"] == 0


def test_dead_letter_does_not_leave_partial_projection(sandbox):
    core, p = sandbox
    e = event()
    def handler(ev):
        p.consume(ev)
        raise RuntimeError("persistent sandbox fault")
    core.bus.subscribe(ClubActivityRecorded, handler)
    enqueue(core, e)
    for _ in range(3):
        assert not core.outbox_processor.process_message(e.event_id)
    m = core.outbox_repository.get_by_id(e.event_id)
    assert m.dead_letter
    assert m.attempt_count == 3
    assert p.coverage()["activities"] == 0
    assert not core.outbox_processor.process_message(e.event_id)


def test_worker_retry_after_restart_preserves_single_projection(sandbox, postgres_url):
    """General Outbox only: no tenant-club delivery or external provider."""
    core, p = sandbox
    e = event()
    calls = []

    def fail_after_projection(ev):
        assert p.consume(ev)
        calls.append(ev.event_id)
        raise RuntimeError("synthetic fault after projection insert")

    core.bus.subscribe(ClubActivityRecorded, fail_after_projection)
    enqueue(core, e)
    assert not core.outbox_processor.process_message(e.event_id)
    assert calls == [e.event_id]
    assert p.coverage()["activities"] == 0
    failed = core.outbox_repository.get_by_id(e.event_id)
    assert failed.attempt_count == 1
    assert not failed.processed
    assert not failed.dead_letter

    restarted = Container(postgres_url)
    projection = OutcomeProjection(restarted.database_provider.session, p.tenant_id)
    assert projection.coverage()["activities"] == 0
    persisted = restarted.outbox_repository.get_by_id(e.event_id)
    assert persisted.attempt_count == 1
    assert not persisted.processed
    restarted.bus.subscribe(ClubActivityRecorded, projection.consume)
    assert restarted.outbox_processor.process_message(e.event_id)
    assert projection.coverage() == {
        "activities": 1, "purchases": 1, "economic_status": "INCONCLUSIVE",
        "incremental_net_profit": None,
    }

    reopened = Container(postgres_url)
    final_projection = OutcomeProjection(reopened.database_provider.session, p.tenant_id)
    reopened.bus.subscribe(ClubActivityRecorded, final_projection.consume)
    delivered = reopened.outbox_repository.get_by_id(e.event_id)
    assert delivered.processed
    assert delivered.processed_at is not None
    assert not delivered.dead_letter
    assert not reopened.outbox_processor.process_message(e.event_id)
    assert not reopened.unit_of_work.run(lambda: final_projection.consume(e))
    assert final_projection.coverage() == projection.coverage()
