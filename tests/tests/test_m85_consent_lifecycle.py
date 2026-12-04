import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from bootstrap.container import Container
from infrastructure.tenancy.postgres import create_tenant_schema
from infrastructure.tenancy.customer_club import create_tenant_club_schema
from presentation.http_api import create_app
from presentation.tenant_club_api import MEMBERS

@pytest.mark.postgres
def test_tenant_consent_lifecycle(postgres_url, monkeypatch):
    core=Container(postgres_url)
    session=core.database_provider.session
    core.unit_of_work.run(lambda:create_tenant_schema(session))
    core.unit_of_work.run(lambda:create_tenant_club_schema(session))
    actors=[{"id":str(uuid4()),"tenant_id":str(uuid4()),"role":"writer","kind":"user","token":"synthetic-"+str(uuid4())} for _ in range(2)]
    monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES",json.dumps(actors))
    a,b=[{"Authorization":"Bearer "+x["token"]} for x in actors]
    grant={"mobile":"09000000061","consent":True,"policy_version":"sandbox-v1","operation_id":str(uuid4())}
    with TestClient(create_app(core,enable_tenant_club=True)) as client:
        assert client.post(MEMBERS,json={**grant,"policy_version":"unknown"},headers=a).status_code==422
        first=client.post(MEMBERS,json=grant,headers=a)
        assert first.status_code==200
        member=first.json()["member_id"]
        assert client.post(MEMBERS,json=grant,headers=a).json()==first.json()
        path=MEMBERS+"/"+member
        withdrawal={"operation_id":str(uuid4())}
        assert client.post(path+"/consent/withdraw",json=withdrawal,headers=b).status_code==404
        assert client.post(path+"/consent/withdraw",json=withdrawal,headers=a).status_code==204
        assert client.post(path+"/consent/withdraw",json=withdrawal,headers=a).status_code==204
        assert client.post(MEMBERS,json=grant,headers=a).status_code==200
        activity={"activity_id":str(uuid4()),"kind":"purchase"}
        assert client.post(path+"/activities",json=activity,headers=a).status_code==403
        assert client.post(MEMBERS,json={**grant,"operation_id":withdrawal["operation_id"]},headers=a).status_code==409
        with session.cursor() as cur:
            cur.execute("SELECT count(*) AS n FROM baios_tenant_club_consent WHERE tenant_id=%s",(actors[0]["tenant_id"],))
            assert cur.fetchone()["n"]==2
        assert client.post(MEMBERS,json={**grant,"operation_id":str(uuid4())},headers=a).status_code==200
        assert client.post(path+"/activities",json=activity,headers=a).status_code==200
