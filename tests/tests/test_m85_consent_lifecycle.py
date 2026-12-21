import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from bootstrap.container import Container
from infrastructure.tenancy.postgres import create_tenant_schema
from infrastructure.tenancy.customer_club import create_tenant_club_schema
from presentation.http_api import create_app
from presentation.tenant_club_api import LOOKUP, MEMBERS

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
        assert client.post(MEMBERS,json={k:v for k,v in grant.items() if k != 'policy_version'},headers=a).status_code==422
        first=client.post(MEMBERS,json=grant,headers=a)
        assert first.status_code==200
        member=first.json()["member_id"]
        assert client.post(MEMBERS,json=grant,headers=a).json()==first.json()
        path=MEMBERS+"/"+member
        lookup = {"mobile": grant["mobile"]}
        assert client.post(LOOKUP, json=lookup, headers=a).json() == first.json()
        withdrawal={"operation_id":str(uuid4())}
        assert client.post(path+"/consent/withdraw",json=withdrawal,headers=b).status_code==404
        assert client.post(path+"/consent/withdraw",json=withdrawal,headers=a).status_code==204
        assert client.post(path+"/consent/withdraw",json=withdrawal,headers=a).status_code==204
        absent = client.post(LOOKUP, json=lookup, headers=b)
        hidden = client.post(LOOKUP, json=lookup, headers=a)
        assert absent.status_code == hidden.status_code == 404
        assert hidden.json() == absent.json()
        replay = client.post(MEMBERS, json=grant, headers=a)
        assert replay.status_code == 409
        assert replay.json() == {"detail": "consent_operation_conflict"}
        activity={"activity_id":str(uuid4()),"kind":"purchase"}
        assert client.post(path+"/activities",json=activity,headers=a).status_code==403
        assert client.post(MEMBERS,json={**grant,"operation_id":withdrawal["operation_id"]},headers=a).status_code==409
        # A conflicting operation on a fresh mobile must roll back membership and outbox.
        assert client.post(MEMBERS,json={**grant,"mobile":"09000000062"},headers=a).status_code==409
        with session.cursor() as cur:
            cur.execute("SELECT count(*) AS n FROM baios_tenant_club_members WHERE tenant_id=%s",(actors[0]["tenant_id"],))
            assert cur.fetchone()["n"]==1
            cur.execute("SELECT count(*) AS n FROM baios_tenant_outbox WHERE tenant_id=%s",(actors[0]["tenant_id"],))
            assert cur.fetchone()["n"]==1
        with session.cursor() as cur:
            cur.execute("SELECT count(*) AS n FROM baios_tenant_club_consent WHERE tenant_id=%s",(actors[0]["tenant_id"],))
            assert cur.fetchone()["n"]==2
        assert client.post(MEMBERS,json={**grant,"operation_id":str(uuid4())},headers=a).status_code==200
        assert client.post(LOOKUP, json=lookup, headers=a).json() == first.json()
        assert client.post(path+"/activities",json=activity,headers=a).status_code==200


@pytest.mark.postgres
def test_legacy_tenant_upgrade_does_not_infer_consent(postgres_url):
    from infrastructure.tenancy.customer_club import upgrade_tenant_consent_schema
    core=Container(postgres_url)
    session=core.database_provider.session
    core.unit_of_work.run(lambda:create_tenant_schema(session))
    core.unit_of_work.run(lambda:create_tenant_club_schema(session))
    tenant,member=uuid4(),uuid4()
    def legacy():
        with session.cursor() as cur:
            cur.execute("DROP TABLE baios_tenant_club_consent")
            cur.execute("INSERT INTO baios_tenant_club_members VALUES (%s,%s,%s,NULL,now())",(tenant,member,"+989000000061"))
    core.unit_of_work.run(legacy)
    for _ in range(2):
        core.unit_of_work.run(lambda:upgrade_tenant_consent_schema(session))
    with session.cursor() as cur:
        cur.execute("SELECT count(*) AS n FROM baios_tenant_club_consent")
        assert cur.fetchone()["n"]==0
        cur.execute("SELECT count(*) AS n FROM baios_tenant_club_members WHERE tenant_id=%s AND member_id=%s",(tenant,member))
        assert cur.fetchone()["n"]==1


@pytest.mark.postgres
def test_withdrawal_serializes_concurrent_activity(postgres_url, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    from uuid import UUID
    from application.use_cases.tenant_consent import TenantConsent
    from application.use_cases.customer_club import CustomerClub, MembershipConsentRequired
    from infrastructure.tenancy.customer_club import PostgresTenantClubRepository, TenantClubOutbox
    from shared.tenant_context import TenantContext

    core = Container(postgres_url)
    session = core.database_provider.session
    core.unit_of_work.run(lambda: create_tenant_schema(session))
    core.unit_of_work.run(lambda: create_tenant_club_schema(session))
    context = TenantContext(uuid4(), uuid4())

    def service():
        local = Container(postgres_url)
        repo = PostgresTenantClubRepository(local.database_provider.session, context)
        return TenantConsent(CustomerClub(repo, local.unit_of_work, TenantClubOutbox(repo.scope, context.tenant_id)))

    consent = service()
    member = consent.enroll("09000000063", None, consent=True, request_id=uuid4(),
                            actor_id=context.actor_id, policy_version="sandbox-v1", operation_id=uuid4())
    locked, attempted, release = Event(), Event(), Event()
    original_append = TenantConsent._append
    original_lock = TenantConsent._lock

    def append(self, *args):
        original_append(self, *args)
        if args[2] == "withdrawn":
            locked.set()
            assert release.wait(10)

    def lock(self, member_id):
        if self is activity_service:
            attempted.set()
        original_lock(self, member_id)

    activity_service = service()
    monkeypatch.setattr(TenantConsent, "_append", append)
    monkeypatch.setattr(TenantConsent, "_lock", lock)
    with ThreadPoolExecutor(max_workers=2) as pool:
        withdrawal = pool.submit(consent.withdraw, member.member_id, uuid4(), context.actor_id, uuid4())
        try:
            assert locked.wait(10)
            activity = pool.submit(activity_service.activity, member.member_id, uuid4(), "visit", uuid4())
            assert attempted.wait(10)
        finally:
            release.set()
        withdrawal.result(timeout=15)
        with pytest.raises(MembershipConsentRequired):
            activity.result(timeout=15)
    with session.cursor() as cur:
        cur.execute("SELECT count(*) AS n FROM baios_tenant_club_activities WHERE tenant_id=%s", (context.tenant_id,))
        assert cur.fetchone()["n"] == 0


@pytest.mark.postgres
def test_scoped_history_hidden_after_withdrawal(postgres_url):
    from application.use_cases.customer_club import CustomerClub
    from application.use_cases.tenant_consent import TenantConsent
    from infrastructure.tenancy.customer_club import PostgresTenantClubRepository, TenantClubOutbox
    from shared.tenant_context import TenantContext

    core = Container(postgres_url)
    session = core.database_provider.session
    core.unit_of_work.run(lambda: create_tenant_schema(session))
    core.unit_of_work.run(lambda: create_tenant_club_schema(session))
    context = TenantContext(uuid4(), uuid4())
    repo = PostgresTenantClubRepository(session, context)
    club = CustomerClub(repo, core.unit_of_work, TenantClubOutbox(repo.scope, context.tenant_id))
    lifecycle = TenantConsent(club)
    member = lifecycle.enroll("09000000064", None, consent=True, request_id=uuid4(),
                              actor_id=context.actor_id, policy_version="sandbox-v1", operation_id=uuid4())
    visit = lifecycle.activity(member.member_id, uuid4(), "visit", uuid4())
    assert club.history(member.member_id, limit=10, offset=0) == [visit]
    lifecycle.withdraw(member.member_id, uuid4(), context.actor_id, uuid4())
    assert club.history(member.member_id, limit=10, offset=0) == []
    assert club.lookup("09000000064") is None
