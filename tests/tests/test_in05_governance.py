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
def trial(postgres_url, monkeypatch):
    monkeypatch.setenv("BAIOS_IN05_SYNTHETIC_ONLY","1")
    core=Container(postgres_url)
    ids=configured_identities(json.dumps([{"id":role,"kind":"user","role":role,"token":role+"-synthetic"} for role in ("owner","reader","writer")]))
    gateway=OutcomeIdentityGateway(core,ids,uuid4())
    s=gateway.resolve("owner-synthetic")
    run=core.unit_of_work.run
    run(s.init)
    core.bus.subscribe(ClubActivityRecorded,s.p.consume)
    e=uuid4()
    now=datetime.now(UTC)
    from infrastructure import outcome_store
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls.current if tz is None else cls.current.astimezone(tz)
    Clock.current=now-timedelta(days=2)
    monkeypatch.setattr(outcome_store,"datetime",Clock)
    run(lambda:s.create(e,Clock.fromtimestamp((now-timedelta(days=1)).timestamp(),UTC),Clock.fromtimestamp((now+timedelta(days=1)).timestamp(),UTC),"synthetic"))
    members=[]
    for i in range(4):
        m=core.customer_club.enroll(f"091222222{i:02d}",None,consent=True,request_id=uuid4()).member_id
        members.append(m)
        run(lambda:s.register_synthetic_member(core,m,uuid4()))
        run(lambda:s.consent(m,True))
        run(lambda:s.assign(e,m,"T" if i<2 else "C"))
    run(lambda:s.lock(e))
    Clock.current=now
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
    reference=uuid4()
    run(lambda:s.register_synthetic_evidence(e,reference,costs_complete=True))
    run(lambda:reviewer.attest(e,reference))
    assert run(lambda:s.evaluate_verified(e))["incremental_net"]==40
    run(lambda:s.cost(e,uuid4(),1))
    assert run(lambda:s.evaluate_verified(e))["status"]=="INCONCLUSIVE"


def test_experiment_window(trial):
    from infrastructure import outcome_store
    core,g,s,e,m=trial
    run=core.unit_of_work.run
    clock=outcome_store.datetime
    original=clock.current
    action=uuid4()
    run(lambda:s.queue(e,m[0],action))
    clock.current=original+timedelta(days=2)
    assert not run(lambda:s.simulate(action))
    with pytest.raises(ValueError,match="Outside observation window"):
        run(lambda:s.queue(e,m[0],uuid4()))


def test_unrelated_cost_does_not_invalidate(trial):
    core,g,s,e,m=trial
    run=core.unit_of_work.run
    reviewer=g.resolve("reader-synthetic")
    reference=uuid4()
    run(lambda:s.register_synthetic_evidence(e,reference,costs_complete=True))
    run(lambda:reviewer.attest(e,reference))
    from infrastructure import outcome_store
    clock=outcome_store.datetime
    other=uuid4()
    start=clock.fromtimestamp((clock.current+timedelta(days=2)).timestamp(),UTC)
    end=clock.fromtimestamp((clock.current+timedelta(days=3)).timestamp(),UTC)
    run(lambda:s.create(other,start,end,"unrelated synthetic"))
    run(lambda:s.cost(other,uuid4(),99))
    assert run(lambda:s.evaluate_verified(e))["status"]=="SYNTHETIC_ONLY"


def test_operation_audit_and_rollback(trial):
    core,g,s,e,m=trial
    run=core.unit_of_work.run
    action=uuid4()
    def aborted():
        s.queue(e,m[0],action)
        raise RuntimeError("rollback")
    with pytest.raises(RuntimeError):
        run(aborted)
    def audit_rows():
        with s.s.cursor() as c:
            c.execute("SELECT operation,detail FROM in05_operation_audit WHERE tenant=%s AND resource=%s",(s.tenant,action))
            return c.fetchall()
    assert run(audit_rows)==[]
    run(lambda:s.queue(e,m[0],action))
    assert run(lambda:s.simulate(action))
    assert {r["operation"] for r in run(audit_rows)}=={"queue","simulate"}


def test_consent_audit_history(trial):
    core,g,s,e,m=trial
    run=core.unit_of_work.run
    run(lambda:s.consent(m[0],False))
    run(lambda:s.consent(m[0],True))
    def history():
        with s.s.cursor() as c:
            c.execute("SELECT detail FROM in05_operation_audit WHERE tenant=%s AND resource=%s AND operation='consent' ORDER BY recorded",(s.tenant,m[0]))
            return [r["detail"] for r in c.fetchall()]
    assert run(history)==["synthetic-purpose:outcome-evaluation:v1:true","synthetic-purpose:outcome-evaluation:v1:false","synthetic-purpose:outcome-evaluation:v1:true"]


def test_unregistered_evidence_rejected(trial):
    core,g,s,e,m=trial
    run=core.unit_of_work.run
    reviewer=g.resolve("reader-synthetic")
    with pytest.raises(ValueError,match="Missing, stale or incomplete"):
        run(lambda:reviewer.attest(e,uuid4()))
    assert run(lambda:s.evaluate_verified(e))["status"]=="INCONCLUSIVE"


def test_incomplete_cost_evidence_rejected(trial):
    core,g,s,e,m=trial
    run=core.unit_of_work.run
    reviewer=g.resolve("reader-synthetic")
    reference=uuid4()
    run(lambda:s.register_synthetic_evidence(e,reference,costs_complete=False))
    with pytest.raises(ValueError,match="Missing, stale or incomplete"):
        run(lambda:reviewer.attest(e,reference))
    assert run(lambda:s.evaluate_verified(e))["status"]=="INCONCLUSIVE"


def test_second_organization_denied(trial):
    core,g,s,e,m=trial
    other=OutcomeIdentityGateway(core,g.identities,uuid4()).resolve("owner-synthetic")
    with pytest.raises(PermissionError,match="organization mismatch"):
        core.unit_of_work.run(other.init)
    with pytest.raises(PermissionError,match="organization mismatch"):
        core.unit_of_work.run(lambda:other.consent(m[0],True))
    with pytest.raises(PermissionError,match="organization mismatch"):
        core.unit_of_work.run(lambda:other.evaluate_verified(e))


def test_financial_purchase_uses_core_contract(trial):
    from application.use_cases.customer_club import ActivityConflict
    core,g,s,e,m=trial
    run=core.unit_of_work.run
    activity,source,request=uuid4(),uuid4(),uuid4()
    def record(member=m[0],amount=100):
        return s.record_financial_purchase(core,member,activity,source,amount,60,request)
    assert run(record)
    assert not run(record)
    with pytest.raises(ActivityConflict):
        run(lambda:record(m[1]))
    with pytest.raises(ValueError,match="Conflicting financial replay"):
        run(lambda:record(amount=101))
    visit=uuid4()
    core.customer_club.record_activity(m[0],visit,"visit",request_id=uuid4())
    with pytest.raises(ActivityConflict):
        run(lambda:s.record_financial_purchase(core,m[0],visit,uuid4(),100,60,uuid4()))
    other=uuid4()
    with pytest.raises(ValueError):
        run(lambda:s.record_financial_purchase(core,m[0],other,source,100,60,uuid4()))
    assert other not in {x.activity_id for x in core.customer_club.history(m[0],limit=10,offset=0)}
    core.outbox_processor.process_pending()
    assert s.p.coverage()["purchases"]==1


def test_consent_scope_rejected(trial):
    core,g,s,e,m=trial
    run=core.unit_of_work.run
    for kwargs in ({"purpose":"advertising"},{"version":"v0"},{"source":"unverified"}):
        with pytest.raises(ValueError,match="Invalid sandbox consent scope"):
            run(lambda:s.consent(m[0],True,**kwargs))
    assert run(lambda:s.may_propose(e,m[0]))


def test_concurrent_revocation_blocks_simulation(trial):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    core,g,s,e,m=trial
    run=core.unit_of_work.run
    action=uuid4()
    run(lambda:s.queue(e,m[0],action))
    revoked=Event()
    release=Event()
    def revoke():
        def operation():
            s.consent(m[0],False)
            revoked.set()
            assert release.wait(10)
        run(operation)
    def simulate():
        assert revoked.wait(10)
        return run(lambda:s.simulate(action))
    with ThreadPoolExecutor(max_workers=2) as pool:
        a=pool.submit(revoke)
        b=pool.submit(simulate)
        try:
            assert revoked.wait(10)
        finally:
            release.set()
        a.result(timeout=15)
        assert b.result(timeout=15) is False


def test_audit_failure_rolls_back_action(trial,monkeypatch):
    core,g,s,e,m=trial
    run=core.unit_of_work.run
    action=uuid4()
    def fail(*args):
        raise RuntimeError("audit unavailable")
    with monkeypatch.context() as patch:
        patch.setattr(s,"_audit",fail)
        with pytest.raises(RuntimeError,match="audit unavailable"):
            run(lambda:s.queue(e,m[0],action))
    run(lambda:s.queue(e,m[0],action))
    assert run(lambda:s.simulate(action))


def test_financial_audit_correlation(trial):
    core,g,s,e,m=trial
    run=core.unit_of_work.run
    activity,source,request=uuid4(),uuid4(),uuid4()
    assert run(lambda:s.record_financial_purchase(core,m[0],activity,source,100,60,request))
    def read():
        with s.s.cursor() as c:
            c.execute("SELECT detail FROM in05_operation_audit WHERE tenant=%s AND resource=%s AND operation='financial_purchase'",(s.tenant,activity))
            return c.fetchone()["detail"]
    detail=run(read)
    evidence=json.loads(detail)
    assert evidence["request_id"]==str(request)
    assert evidence["source"]==str(source)
    assert (evidence["sales"],evidence["cogs"])==(100,60)
    from uuid import UUID
    UUID(evidence["event_id"])


def test_snapshot_concurrent_cost_change(trial,monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    core,gate,s,e,m=trial
    run=core.unit_of_work.run
    reviewer=gate.resolve("reader-synthetic")
    reference=uuid4()
    run(lambda:s.register_synthetic_evidence(e,reference,costs_complete=True))
    run(lambda:reviewer.attest(e,reference))
    snapshot=Event()
    committed=Event()
    original=s.digest
    def pause(exp):
        digest=original(exp)
        snapshot.set()
        assert committed.wait(10)
        return digest
    def writer():
        assert snapshot.wait(10)
        try:
            run(lambda:s.cost(e,uuid4(),7))
        finally:
            committed.set()
    with monkeypatch.context() as patch:
        patch.setattr(s,"digest",pause)
        with ThreadPoolExecutor(max_workers=1) as pool:
            future=pool.submit(writer)
            result=run(lambda:s.evaluate_verified(e))
            future.result(timeout=15)
    assert result["status"]=="SYNTHETIC_ONLY"
    assert result["incremental_net"]==0
    assert run(lambda:s.evaluate_verified(e))["status"]=="INCONCLUSIVE"


def test_consent_proof_replay_rejected(trial):
    core,g,s,e,m=trial
    run=core.unit_of_work.run
    proof=uuid4()
    run(lambda:s.consent(m[0],False,proof=proof))
    with pytest.raises(ValueError,match="Consent proof already used"):
        run(lambda:s.consent(m[0],True,proof=proof))
    with pytest.raises(ValueError,match="Consent proof already used"):
        run(lambda:s.consent(m[1],True,proof=proof))
    assert not run(lambda:s.may_propose(e,m[0]))


def test_independent_financial_trace(trial):
    core,g,s,e,m=trial
    run=core.unit_of_work.run
    a,source,req=uuid4(),uuid4(),uuid4()
    assert run(lambda:s.record_financial_purchase(core,m[0],a,source,100,60,req))
    reviewer=g.resolve("reader-synthetic")
    assert run(lambda:reviewer.verify_financial_trace(core,a))
    assert not run(lambda:reviewer.verify_financial_trace(core,uuid4()))
    def tamper():
        with s.s.cursor() as c:
            c.execute("UPDATE in05_operation_audit SET detail=%s WHERE tenant=%s AND resource=%s",
                      ("request:"+str(uuid4())+";event:"+str(uuid4()),s.tenant,a))
    run(tamper)
    assert not run(lambda:reviewer.verify_financial_trace(core,a))


def test_assignment_denied_at_start_without_lock(trial):
    from infrastructure import outcome_store
    core,gate,s,_,members=trial
    run=core.unit_of_work.run
    clock=outcome_store.datetime
    exp=uuid4()
    start=clock.fromtimestamp((clock.current+timedelta(hours=1)).timestamp(),UTC)
    end=clock.fromtimestamp((clock.current+timedelta(hours=2)).timestamp(),UTC)
    run(lambda:s.create(exp,start,end,"synthetic boundary"))
    assert run(lambda:s.assign(exp,members[0],"T"))
    def snapshot():
        with s.s.cursor() as c:
            c.execute("SELECT locked FROM in05_experiment WHERE tenant=%s AND id=%s",(s.tenant,exp))
            locked=c.fetchone()["locked"]
            c.execute("SELECT member FROM in05_assignment WHERE tenant=%s AND experiment=%s",(s.tenant,exp))
            return locked,{r["member"] for r in c.fetchall()}
    assert run(snapshot)==(False,{members[0]})
    clock.current=start
    with pytest.raises(ValueError,match="Experiment closed to assignment"):
        run(lambda:s.assign(exp,members[1],"C"))
    clock.current=start+timedelta(seconds=1)
    with pytest.raises(ValueError,match="Experiment closed to assignment"):
        run(lambda:s.assign(exp,members[2],"C"))
    assert run(snapshot)==(False,{members[0]})


def test_governed_rejects_caller_evidence(trial):
    core,g,s,e,m=trial
    run=core.unit_of_work.run
    with pytest.raises(PermissionError,match="verified evidence"):
        run(lambda:s.evaluate(e,coverage_ref=uuid4(),costs_complete=True))
    assert run(lambda:s.evaluate(e))["status"]=="INCONCLUSIVE"
    ref=uuid4()
    run(lambda:s.register_synthetic_evidence(e,ref,costs_complete=True))
    run(lambda:g.resolve("reader-synthetic").attest(e,ref))
    assert run(lambda:s.evaluate(e))["status"]=="SYNTHETIC_ONLY"


def test_revocation_invalidates_attestation(trial):
    core,g,s,e,m=trial
    run=core.unit_of_work.run
    reviewer=g.resolve("reader-synthetic")
    ref=uuid4()
    run(lambda:s.register_synthetic_evidence(e,ref,costs_complete=True))
    run(lambda:reviewer.attest(e,ref))
    assert run(lambda:s.evaluate(e))["status"]=="SYNTHETIC_ONLY"
    run(lambda:s.consent(m[0],False))
    assert run(lambda:s.evaluate(e))["reason"]=="scoped_consent_missing"
    with pytest.raises(PermissionError):
        run(lambda:s.register_synthetic_evidence(e,uuid4(),costs_complete=True))
    run(lambda:s.consent(m[0],True))
    assert run(lambda:s.evaluate(e))["reason"]=="missing_or_stale_attestation"


def test_unregistered_activity_ignored(trial):
    core,g,s,e,m=trial
    run=core.unit_of_work.run
    foreign=core.customer_club.enroll("09122222999",None,consent=True,request_id=uuid4()).member_id
    with pytest.raises(PermissionError,match="Registered synthetic fixture"):
        run(lambda:s.consent(foreign,True))
    before=s.p.coverage()
    core.customer_club.record_activity(foreign,uuid4(),"visit",request_id=uuid4())
    core.outbox_processor.process_pending()
    assert s.p.coverage()==before
    with pytest.raises(PermissionError,match="before activity"):
        run(lambda:s.register_synthetic_member(core,foreign,uuid4()))


def test_financial_trace_detects_amount_and_source_tampering(trial):
    core,g,s,e,m=trial
    run=core.unit_of_work.run
    a,source,req=uuid4(),uuid4(),uuid4()
    assert run(lambda:s.record_financial_purchase(core,m[0],a,source,100,60,req))
    reviewer=g.resolve("reader-synthetic")
    def verify():
        return reviewer.verify_financial_trace(core,a)
    assert run(verify)
    def change(sales,source_id):
        with s.s.cursor() as c:
            c.execute("UPDATE in05_purchase SET sales=%s,source=%s WHERE tenant=%s AND activity=%s",
                      (sales,source_id,s.tenant,a))
    run(lambda:change(101,source))
    assert not run(verify)
    run(lambda:change(100,uuid4()))
    assert not run(verify)
    run(lambda:change(100,source))
    assert run(verify)


def test_late_refund_preserves_cutoff_attestation(trial):
    core,g,s,e,m=trial
    run=core.unit_of_work.run
    a,source,req=uuid4(),uuid4(),uuid4()
    assert run(lambda:s.record_financial_purchase(core,m[0],a,source,100,60,req))
    # Synthetic fixture only: close the observation immediately after the purchase.
    def close_window():
        with s.s.cursor() as c:
            c.execute("SELECT occurred_at FROM in05_activity WHERE tenant_id=%s AND activity_id=%s",(s.tenant,a))
            end=c.fetchone()["occurred_at"]+timedelta(microseconds=1)
            c.execute("UPDATE in05_experiment SET ends=%s WHERE tenant=%s AND id=%s",(end,s.tenant,e))
    run(close_window)
    ref=uuid4()
    reviewer=g.resolve("reader-synthetic")
    run(lambda:s.register_synthetic_evidence(e,ref,costs_complete=True))
    run(lambda:reviewer.attest(e,ref))
    assert run(lambda:s.evaluate(e))["incremental_net"]==40
    assert run(lambda:s.refund(a,uuid4(),20,10))
    assert run(lambda:s.evaluate(e))["incremental_net"]==40
