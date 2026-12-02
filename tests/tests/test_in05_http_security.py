import json
from uuid import uuid4
from datetime import UTC,datetime,timedelta
import pytest
from fastapi.testclient import TestClient
from bootstrap.container import Container
from presentation.http_api import create_app
from presentation.sandbox_identity import configured_identities
from infrastructure.outcome_identity_gateway import OutcomeIdentityGateway

pytestmark=pytest.mark.postgres

@pytest.fixture
def setup(postgres_url,monkeypatch):
    monkeypatch.setenv("BAIOS_IN05_SYNTHETIC_ONLY","1")
    core=Container(postgres_url)
    cfg=json.dumps([{"id":i,"kind":k,"role":r,"token":i+"-synthetic"} for i,k,r in (
        ("owner","user","owner"),("seller","user","writer"),("reader","user","reader"),("agent","service","writer"))])
    monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES",cfg)
    tenant=uuid4()
    gateway=OutcomeIdentityGateway(core,configured_identities(cfg),tenant)
    s=gateway.resolve("owner-synthetic")
    core.unit_of_work.run(s.init)
    client=TestClient(create_app(core,outcome_tenant=str(tenant)))
    member=core.customer_club.enroll("09123333333",None,consent=True,request_id=uuid4()).member_id
    core.unit_of_work.run(lambda:s.register_synthetic_member(core,member,uuid4()))
    return core,s,client,member

def headers(role):
    return {"Authorization":"Bearer "+role+"-synthetic"}

def test_auth_and_spoofing(setup):
    core,s,client,m=setup
    url=f"/v1/outcomes/members/{m}/consent"
    assert client.post(url,json={"allowed":True}).status_code==401
    assert client.post(url,json={"allowed":True},headers=headers("invalid")).status_code==401
    for role in ("reader","agent"):
        assert client.post(url,json={"allowed":True},headers={**headers(role),"X-Role":"owner"}).status_code==403
    assert client.post(url,json={"allowed":True,"tenant":str(uuid4())},headers=headers("owner")).status_code==422
    assert client.post(url,json={"allowed":"false"},headers=headers("owner")).status_code==422
    assert client.post(url,json={"allowed":True},headers=headers("seller")).status_code==200
    assert client.post(f"/v1/outcomes/members/{uuid4()}/consent",json={"allowed":True},headers=headers("owner")).status_code==404

def test_locked_and_unknown(setup):
    core,s,client,m=setup
    e=uuid4()
    now=datetime.now(UTC)
    core.unit_of_work.run(lambda:s.create(e,now-timedelta(days=1),now+timedelta(days=1),"synthetic"))
    url=f"/v1/outcomes/experiments/{e}"
    assert client.post(url+"/lock",headers=headers("seller")).status_code==403
    assert client.post(url+"/lock",headers=headers("owner")).status_code==409
    response=client.get(url,headers=headers("reader"))
    assert response.status_code==200
    assert response.json()["status"]=="INCONCLUSIVE"
    assert client.get(url,headers=headers("agent")).status_code==403
    assert client.post(f"/v1/outcomes/actions/{uuid4()}/simulate",headers=headers("owner")).status_code==404

def test_disabled_by_default(setup):
    core,s,client,m=setup
    off=TestClient(create_app(core))
    assert off.post(f"/v1/outcomes/members/{m}/consent",json={"allowed":True},headers=headers("owner")).status_code==404


def test_outcome_audit_transient_failure_recovers(setup,monkeypatch):
    from psycopg import OperationalError
    from uuid import UUID
    core,s,client,m=setup
    repo=core.repository_provider.access_audit_repository
    original=repo.record_outcome
    calls=[]
    def transient(request_id,status):
        calls.append(request_id)
        if len(calls)==1:
            raise OperationalError("synthetic transient failure")
        return original(request_id,status)
    monkeypatch.setattr(repo,"record_outcome",transient)
    response=client.post(f"/v1/outcomes/members/{m}/consent",json={"allowed":True},headers=headers("owner"))
    assert response.status_code==200
    request=UUID(response.headers["X-Request-ID"])
    assert calls==[request,request]
    assert repo.get_by_request_id(request).http_status==200


def test_outcome_audit_persistent_failure_is_visible(setup,monkeypatch):
    from psycopg import OperationalError
    core,s,client,m=setup
    repo=core.repository_provider.access_audit_repository
    calls=[]
    def fail(request_id,status):
        calls.append(request_id)
        raise OperationalError("synthetic persistent failure")
    monkeypatch.setattr(repo,"record_outcome",fail)
    response=client.post(f"/v1/outcomes/members/{m}/consent",json={"allowed":True},headers=headers("owner"))
    assert response.status_code==503
    assert response.json()["operation_may_have_committed"] is True
    assert len(calls)==2 and calls[0]==calls[1]


def test_durable_receipt_after_audit_failure(setup,monkeypatch,postgres_url):
    from psycopg import OperationalError
    from uuid import UUID
    core,s,client,m=setup
    repo=core.repository_provider.access_audit_repository
    def fail(*args):
        raise OperationalError("synthetic audit outage")
    with monkeypatch.context() as patch:
        patch.setattr(repo,"record_outcome",fail)
        response=client.post(f"/v1/outcomes/members/{m}/consent",json={"allowed":True},headers=headers("owner"))
    assert response.status_code==503
    request=UUID(response.headers["X-Request-ID"])
    restarted=Container(postgres_url)
    from infrastructure.outcome_projection import OutcomeProjection
    from infrastructure.outcome_store import GovernedOutcomeStore
    store=GovernedOutcomeStore(OutcomeProjection(restarted.database_provider.session,s.tenant),s.actor,"owner")
    result=restarted.unit_of_work.run(lambda:store.recover_http_receipt(request))
    assert result=={"status":"COMMITTED","operation":"consent","resource":str(m),"http_status":None,"result":{"allowed":True}}
    assert restarted.unit_of_work.run(lambda:store.recover_http_receipt(uuid4()))=={"status":"UNKNOWN"}


def test_access_audit_failure_prevents_consent_mutation(setup,monkeypatch):
    from psycopg import OperationalError
    from uuid import UUID
    core,s,client,m=setup
    run=core.unit_of_work.run
    run(lambda:s.consent(m,False))
    repo=core.repository_provider.access_audit_repository
    def snapshot():
        with s.s.cursor() as c:
            c.execute("SELECT allowed FROM in05_consent WHERE tenant=%s AND member=%s",(s.tenant,m))
            allowed=c.fetchone()["allowed"]
            c.execute("SELECT count(*) AS n FROM in05_consent_proof WHERE tenant=%s AND member=%s",(s.tenant,m))
            return allowed,c.fetchone()["n"]
    before=run(snapshot)
    attempts=[]
    def fail(decision):
        attempts.append(decision)
        raise OperationalError("synthetic access audit outage")
    with monkeypatch.context() as patch:
        patch.setattr(repo,"record",fail)
        response=client.post(f"/v1/outcomes/members/{m}/consent",json={"allowed":True},headers=headers("owner"))
    assert response.status_code==503
    assert response.json()["detail"]=="audit_unavailable"
    request=UUID(response.headers["X-Request-ID"])
    assert len(attempts)==1 and attempts[0].request_id==request
    assert attempts[0].decision=="allowed"
    assert run(snapshot)==before
    assert before[0] is False
    assert run(lambda:s.recover_http_receipt(request))=={"status":"UNKNOWN"}


def test_unregistered_core_member_rejected(setup):
    core,s,client,m=setup
    other=core.customer_club.enroll("09123333999",None,consent=True,request_id=uuid4()).member_id
    response=client.post(f"/v1/outcomes/members/{other}/consent",json={"allowed":True},headers=headers("owner"))
    assert response.status_code==403


def test_explicit_synthetic_mode_required(setup,monkeypatch):
    core,s,client,m=setup
    monkeypatch.delenv("BAIOS_IN05_SYNTHETIC_ONLY")
    with pytest.raises(ValueError,match="Explicit synthetic sandbox"):
        create_app(core,outcome_tenant=str(s.tenant))
    with pytest.raises(PermissionError,match="Explicit synthetic sandbox"):
        core.unit_of_work.run(lambda:s.consent(m,True))


def test_receipt_rejects_mismatched_actor_and_action(setup):
    from infrastructure.security.access_audit_repository import AccessDecision
    core,s,client,m=setup
    repo=core.repository_provider.access_audit_repository
    run=core.unit_of_work.run
    for actor,role,action in (("other-owner","owner","outcome_consent"),
                              ("owner","owner","outcome_lock"),
                              ("owner","reader","outcome_consent")):
        req=uuid4()
        repo.record(AccessDecision(req,action,role,"allowed",datetime.now(UTC),actor,"user"))
        with pytest.raises(PermissionError,match="Receipt access mismatch"):
            run(lambda:s.record_http_receipt(req,"consent",m,{"allowed":True}))
        assert run(lambda:s.recover_http_receipt(req))=={"status":"UNKNOWN"}


def test_receipt_persists_exact_http_result(setup):
    from uuid import UUID
    core,s,client,m=setup
    response=client.post(f"/v1/outcomes/members/{m}/consent",json={"allowed":False},headers=headers("owner"))
    assert response.status_code==200
    req=UUID(response.headers["X-Request-ID"])
    result=core.unit_of_work.run(lambda:s.recover_http_receipt(req))
    assert result["result"]==response.json()=={"allowed":False}
    assert result["http_status"]==200
    assert result["operation"]=="consent"
