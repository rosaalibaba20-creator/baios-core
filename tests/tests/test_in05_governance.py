from datetime import UTC,datetime,timedelta
from uuid import uuid4
import json
import pytest
from bootstrap.container import Container
from presentation.sandbox_identity import configured_identities
from infrastructure.outcome_identity_gateway import OutcomeIdentityGateway
from domains.customer_club.events import ClubActivityRecorded

pytestmark=pytest.mark.postgres

@pytest.fixture
def trial(postgres_url):
    core=Container(postgres_url)
    ids=configured_identities(json.dumps([{"id":role,"kind":"user","role":role,"token":role+"-synthetic"} for role in ("owner","reader","writer")]))
    gateway=OutcomeIdentityGateway(core,ids,uuid4())
    s=gateway.resolve("owner-synthetic")
    run=core.unit_of_work.run
    run(s.init)
    core.bus.subscribe(ClubActivityRecorded,s.p.consume)
    e=uuid4()
    now=datetime.now(UTC)
    run(lambda:s.create(e,now-timedelta(days=1),now+timedelta(days=1),"synthetic"))
    members=[]
    for i in range(4):
        m=core.customer_club.enroll(f"091222222{i:02d}",None,consent=True,request_id=uuid4()).member_id
        members.append(m)
        run(lambda:s.consent(m,True))
        run(lambda:s.assign(e,m,"T" if i<2 else "C"))
    run(lambda:s.lock(e))
    return core,gateway,s,e,members

def test_gateway_and_lock(trial):
    core,g,s,e,m=trial
    with pytest.raises(PermissionError):
        g.resolve("bad")
    with pytest.raises(PermissionError):
        core.unit_of_work.run(lambda:g.resolve("reader-synthetic").cost(e,uuid4(),1))
    with pytest.raises(ValueError):
        core.unit_of_work.run(lambda:s.assign(e,m[0],"C"))

def test_revoke_cancels_queue(trial):
    core,g,s,e,m=trial
    run=core.unit_of_work.run
    action=uuid4()
    run(lambda:s.queue(e,m[0],action))
    run(lambda:s.consent(m[0],False))
    assert not run(lambda:s.simulate(action))
    with pytest.raises(PermissionError):
        run(lambda:s.queue(e,m[0],uuid4()))

def test_atomic_purchase_and_evidence(trial):
    core,g,s,e,m=trial
    run=core.unit_of_work.run
    a,source,req=uuid4(),uuid4(),uuid4()
    def record():
        return s.record_financial_purchase(core,m[0],a,source,100,60,req)
    def fail():
        record()
        raise RuntimeError("rollback")
    with pytest.raises(RuntimeError):
        run(fail)
    assert not core.customer_club.history(m[0],limit=10,offset=0)
    assert run(record)
    assert not run(record)
    core.outbox_processor.process_pending()
    assert s.p.coverage()["purchases"]==1
    assert run(lambda:s.evaluate_verified(e))["status"]=="INCONCLUSIVE"
    reviewer=g.resolve("reader-synthetic")
    run(lambda:reviewer.attest(e,uuid4()))
    assert run(lambda:s.evaluate_verified(e))["incremental_net"]==40
    run(lambda:s.cost(e,uuid4(),1))
    assert run(lambda:s.evaluate_verified(e))["status"]=="INCONCLUSIVE"
