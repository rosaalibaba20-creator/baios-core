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
