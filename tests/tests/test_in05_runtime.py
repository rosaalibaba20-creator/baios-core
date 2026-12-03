from uuid import uuid4
import pytest
from bootstrap.container import Container
from infrastructure.outcome_projection import OutcomeProjection
from infrastructure.outcome_store import GovernedOutcomeStore
from infrastructure.outcome_runtime import SandboxProjectionRuntime

pytestmark=pytest.mark.postgres


def test_opt_in_disable_replay_and_atomic_recovery(postgres_url,monkeypatch):
    monkeypatch.setenv("BAIOS_IN05_SYNTHETIC_ONLY","1")
    core=Container(postgres_url)
    store=GovernedOutcomeStore(OutcomeProjection(core.database_provider.session,uuid4()),uuid4(),"owner")
    run=core.unit_of_work.run
    run(store.init)
    runtime=SandboxProjectionRuntime(core,store)
    member=core.customer_club.enroll("09123333901",None,consent=True,request_id=uuid4()).member_id
    run(lambda:store.register_synthetic_member(core,member,uuid4()))
    def visit():
        req=uuid4()
        core.customer_club.record_activity(member,uuid4(),"visit",request_id=req)
        core.outbox_processor.process_pending()
        return core.outbox_repository.trace_request(req)[0]["message_id"]
    first=visit()
    assert store.p.coverage()["activities"]==0
    runtime.enable()
    runtime.enable()
    second=visit()
    assert store.p.coverage()["activities"]==1
    runtime.disable()
    third=visit()
    assert store.p.coverage()["activities"]==1
    runtime.enable()
    with pytest.raises(ValueError,match="Processed club activity"):
        runtime.replay_processed([first,str(uuid4())])
    assert store.p.coverage()["activities"]==1
    before=core.outbox_repository.get_by_id(first)
    assert runtime.replay_processed([first,second,third])==2
    assert runtime.replay_processed([first,second,third])==0
    after=core.outbox_repository.get_by_id(first)
    assert (after.processed,after.attempt_count,after.processed_at)==(before.processed,before.attempt_count,before.processed_at)
    assert store.p.coverage()["activities"]==3
    monkeypatch.delenv("BAIOS_IN05_SYNTHETIC_ONLY")
    visit()
    assert store.p.coverage()["activities"]==3


def test_governed_migration_replay_and_unknown_ledger(postgres_url,monkeypatch):
    monkeypatch.setenv("BAIOS_IN05_SYNTHETIC_ONLY","1")
    core=Container(postgres_url)
    store=GovernedOutcomeStore(OutcomeProjection(core.database_provider.session,uuid4()),uuid4(),"owner")
    run=core.unit_of_work.run
    def fail():
        store.init()
        raise RuntimeError("rollback all")
    with pytest.raises(RuntimeError,match="rollback all"):
        run(fail)
    def ledger_exists():
        with store.s.cursor() as c:
            c.execute("SELECT to_regclass('in05_schema_migration') AS ledger")
            return c.fetchone()["ledger"]
    assert run(ledger_exists) is None
    run(store.init)
    run(store.init)
    def versions():
        with store.s.cursor() as c:
            c.execute("SELECT version FROM in05_schema_migration ORDER BY version")
            return [r["version"] for r in c.fetchall()]
    assert run(versions)==[1,2]
    def corrupt():
        with store.s.cursor() as c:
            c.execute("INSERT INTO in05_schema_migration(version,migration) VALUES (99,'unknown')")
    run(corrupt)
    with pytest.raises(RuntimeError,match="migration required"):
        SandboxProjectionRuntime(core,store).enable()
