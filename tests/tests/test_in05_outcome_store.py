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


def test_legacy_refund_migration_is_atomic_and_fail_closed(trial):
    core,s,e,m,a,source=trial
    run=core.unit_of_work.run
    legacy=uuid4()
    def old_schema():
        with s.s.cursor() as c:
            c.execute("ALTER TABLE in05_refund DROP COLUMN recorded_at")
            c.execute("DELETE FROM in05_schema_migration WHERE version=1")
            c.execute("INSERT INTO in05_refund VALUES (%s,%s,%s,10,5)",(s.tenant,a,legacy))
    run(old_schema)
    def abort_migration():
        s.init()
        raise RuntimeError("migration rollback")
    with pytest.raises(RuntimeError,match="migration rollback"):
        run(abort_migration)
    def state():
        with s.s.cursor() as c:
            c.execute("SELECT count(*) AS n FROM in05_schema_migration")
            versions=c.fetchone()["n"]
            c.execute("""SELECT count(*) AS n FROM information_schema.columns
                WHERE table_schema=current_schema() AND table_name='in05_refund' AND column_name='recorded_at'""")
            columns=c.fetchone()["n"]
            c.execute("SELECT sales,cogs FROM in05_refund WHERE tenant=%s AND id=%s",(s.tenant,legacy))
            return versions,columns,c.fetchone()
    assert run(state)==(0,0,{"sales":10,"cogs":5})
    run(s.init)
    run(s.init)
    assert run(state)==(1,1,{"sales":10,"cogs":5})
    result=run(lambda:s.evaluate(e,coverage_ref=uuid4(),costs_complete=True))
    assert result["reason"]=="legacy_refund_timestamp_unknown"
    assert result["incremental_net"] is None


def test_refund_cutoff_excludes_boundary_and_late_entries(trial):
    core,s,e,m,a,source=trial
    run=core.unit_of_work.run
    first,boundary,late=uuid4(),uuid4(),uuid4()
    for ref,amount,cost in ((first,10,5),(boundary,20,10),(late,30,15)):
        assert run(lambda:s.refund(a,ref,amount,cost))
    def fixture_times():
        with s.s.cursor() as c:
            c.execute("SELECT ends FROM in05_experiment WHERE tenant=%s AND id=%s",(s.tenant,e))
            end=c.fetchone()["ends"]
            for ref,when in ((first,end-timedelta(microseconds=1)),(boundary,end),(late,end+timedelta(seconds=1))):
                c.execute("UPDATE in05_refund SET recorded_at=%s WHERE tenant=%s AND id=%s",(when,s.tenant,ref))
    run(fixture_times)
    result=run(lambda:s.evaluate(e,coverage_ref=uuid4(),costs_complete=True))
    assert result["incremental_net"]==35
    assert not run(lambda:s.refund(a,boundary,20,10))
    with pytest.raises(ValueError,match="Refund exceeds purchase"):
        run(lambda:s.refund(a,uuid4(),41,1))
