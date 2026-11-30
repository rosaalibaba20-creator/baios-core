from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from datetime import UTC, datetime, timedelta
from uuid import uuid4
import pytest
from bootstrap.container import Container
from domains.customer_club.events import ClubActivityRecorded
from infrastructure.outcome_projection import OutcomeProjection
from infrastructure.outcome_store import OutcomeStore

pytestmark=pytest.mark.postgres

@pytest.fixture
def trial(postgres_url):
    core=Container(postgres_url)
    p=OutcomeProjection(core.database_provider.session,uuid4())
    s=OutcomeStore(p,uuid4(),"owner")
    run=core.unit_of_work.run
    run(s.init)
    core.bus.subscribe(ClubActivityRecorded,p.consume)
    exp=uuid4()
    now=datetime.now(UTC)
    run(lambda:s.create(exp,now-timedelta(days=1),now+timedelta(days=1),"v1 synthetic"))
    members=[]
    for i in range(4):
        m=core.customer_club.enroll(f"091211111{i:02d}",None,consent=True,request_id=uuid4()).member_id
        members.append(m)
        run(lambda:s.consent(m,True))
        run(lambda:s.assign(exp,m,"T" if i<2 else "C"))
    a=uuid4()
    core.customer_club.record_activity(members[0],a,"purchase",request_id=uuid4())
    core.outbox_processor.process_pending()
    source=uuid4()
    run(lambda:s.purchase(a,source,100,60))
    return core,s,exp,members,a,source

def test_financial_replay_and_cost(trial):
    core,s,e,m,a,source=trial
    run=core.unit_of_work.run
    assert not run(lambda:s.purchase(a,source,100,60))
    with pytest.raises(ValueError):
        run(lambda:s.purchase(a,source,101,60))
    k=uuid4()
    assert run(lambda:s.cost(e,k,10))
    assert not run(lambda:s.cost(e,k,10))
    result=run(lambda:s.evaluate(e,coverage_ref=uuid4(),costs_complete=True))
    assert result["incremental_net"]==30
    assert result["status"]=="SYNTHETIC_ONLY"

def test_concurrent_refund(trial):
    core,s,e,m,a,source=trial
    barrier=Barrier(2)
    def worker():
        barrier.wait(timeout=5)
        try:
            return core.unit_of_work.run(lambda:s.refund(a,uuid4(),70,40))
        except ValueError:
            return False
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures=[pool.submit(worker) for _ in range(2)]
        assert sorted(f.result(timeout=15) for f in futures)==[False,True]
    result=core.unit_of_work.run(lambda:s.evaluate(e,coverage_ref=uuid4(),costs_complete=True))
    assert result["incremental_net"]==10

def test_refund_rollback_and_replay(trial):
    core,s,e,m,a,source=trial
    run=core.unit_of_work.run
    k=uuid4()
    def fail():
        s.refund(a,k,20,10)
        raise RuntimeError("injected")
    with pytest.raises(RuntimeError):
        run(fail)
    assert run(lambda:s.refund(a,k,20,10))
    assert not run(lambda:s.refund(a,k,20,10))
    assert run(lambda:s.evaluate(e,coverage_ref=uuid4(),costs_complete=True))["incremental_net"]==30

def test_consent_and_assignment_persist(trial,postgres_url):
    core,s,e,m,a,source=trial
    run=core.unit_of_work.run
    assert run(lambda:s.may_propose(e,m[0]))
    assert not run(lambda:s.may_propose(e,m[2]))
    with pytest.raises(ValueError):
        run(lambda:s.assign(e,m[0],"C"))
    run(lambda:s.consent(m[0],False))
    restarted=Container(postgres_url)
    s2=OutcomeStore(OutcomeProjection(restarted.database_provider.session,s.tenant),s.actor,"owner")
    assert not restarted.unit_of_work.run(lambda:s2.may_propose(e,m[0]))
    result=restarted.unit_of_work.run(lambda:s2.evaluate(e,coverage_ref=uuid4(),costs_complete=True))
    assert result["metrics"]["n_t"]==2

def test_role_and_scope(trial):
    core,s,e,m,a,source=trial
    run=core.unit_of_work.run
    agent=OutcomeStore(s.p,uuid4(),"agent")
    with pytest.raises(PermissionError):
        run(lambda:agent.refund(a,uuid4(),1,1))
    with pytest.raises(PermissionError):
        run(lambda:agent.evaluate(e,coverage_ref=uuid4()))
    other=OutcomeStore(OutcomeProjection(s.s,uuid4()),uuid4(),"owner")
    with pytest.raises(LookupError):
        run(lambda:other.evaluate(e,coverage_ref=uuid4()))
    with pytest.raises(ValueError):
        run(lambda:other.purchase(a,uuid4(),1,1))
    assert run(lambda:s.evaluate(e,coverage_ref=uuid4()))["status"]=="INCONCLUSIVE"
