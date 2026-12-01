from uuid import uuid4
import pytest
from bootstrap.container import Container
from domains.import_events import SyntheticImportRecorded
from infrastructure.synthetic_import_store import SyntheticImportStore,canonical,digest_rows,consumer_fact

def row():
    return {"id":"SYN-1","customer":"SYN-C1","date":"2025-03-21T12:00:00+03:30","net":100,"cogs":60,"classification":"SYNTHETIC"}

def test_contract():
    r=row()
    a,s=uuid4(),uuid4()
    assert consumer_fact(r,a,s)=={"activity_id":a,"source_id":s,"net_sales":100,"net_cogs":60,"currency":"TOMAN"}
    assert canonical(r)["date"]=="2025-03-21T08:30:00+00:00"

def test_bad_contract():
    for change in ({"net":True},{"classification":"REAL"},{"date":"2025-03-21"},{"customer":"actual"}):
        with pytest.raises(ValueError):
            canonical(dict(row(),**change))

@pytest.fixture
def ledger(postgres_url):
    core=Container(postgres_url)
    store=SyntheticImportStore(core,uuid4())
    core.unit_of_work.run(store.init)
    core.bus.subscribe(SyntheticImportRecorded,store.consume)
    return core,store

@pytest.mark.postgres
def test_replay_restart(ledger):
    core,s=ledger
    b=uuid4(); rows=[canonical(row())]; d=digest_rows(rows)
    run=core.unit_of_work.run
    assert run(lambda:s.commit(b,rows,d))
    assert run(s.counts)==(1,1,0)
    assert core.outbox_processor.process_pending()==1
    assert run(s.counts)==(1,1,1)
    restarted=SyntheticImportStore(core,s.tenant)
    assert not run(lambda:restarted.commit(uuid4(),rows,d))
    assert core.outbox_processor.process_pending()==0
    assert run(restarted.counts)==(1,1,1)

@pytest.mark.postgres
def test_rollback_and_conflict(ledger):
    core,s=ledger; run=core.unit_of_work.run
    rows=[canonical(row())]; d=digest_rows(rows)
    def fail():
        s.commit(uuid4(),rows,d)
        raise RuntimeError("injected")
    with pytest.raises(RuntimeError): run(fail)
    assert run(s.counts)==(0,0,0)
    assert core.outbox_processor.process_pending()==0
    with pytest.raises(ValueError): run(lambda:s.commit(uuid4(),rows,"invalid"))
    assert run(lambda:s.commit(uuid4(),rows,d))
    changed=[dict(rows[0],net=101)]
    with pytest.raises(ValueError):run(lambda:s.commit(uuid4(),changed,digest_rows(changed)))
    assert run(s.counts)==(1,1,0)

@pytest.mark.postgres
def test_scope_and_retry(ledger):
    core,s=ledger; run=core.unit_of_work.run
    other=SyntheticImportStore(core,uuid4())
    rows=[canonical(row())]; d=digest_rows(rows)
    assert run(lambda:s.commit(uuid4(),rows,d))
    assert run(other.counts)==(0,0,0)
    def fail(event):raise RuntimeError("injected delivery failure")
    core.bus.subscribe(SyntheticImportRecorded,fail)
    assert core.outbox_processor.process_pending()==0
    assert run(s.counts)==(1,1,0)
    core.bus.handlers[SyntheticImportRecorded].remove(fail)
    assert core.outbox_processor.process_pending()==1
    assert run(s.counts)==(1,1,1)
