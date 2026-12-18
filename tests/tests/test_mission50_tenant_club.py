import json
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from bootstrap.container import Container
from infrastructure.tenancy.customer_club import create_tenant_club_schema
from infrastructure.tenancy.postgres import PostgresTenantRepository, create_tenant_schema
from presentation.http_api import create_app
from presentation.tenant_club_api import LOOKUP, MEMBERS, RECOMMENDATION, REPORT
from shared.tenant_context import TenantContext


def identity(tenant, role):
    return {"id": str(uuid4()), "kind": "user", "role": role,
            "tenant_id": str(tenant), "token": f"synthetic-{uuid4()}"}


def headers(actor, asserted_tenant=None):
    return {
        "Authorization": f"Bearer {actor['token']}",
        **({"X-Tenant-ID": str(asserted_tenant)} if asserted_tenant is not None else {}),
    }


REPORT_DATES = {"from_date": "2020-01-01", "to_date": "2090-01-01"}


def test_tenant_club_is_opt_in_and_requires_postgres(monkeypatch):
    monkeypatch.delenv("BAIOS_SANDBOX_IDENTITIES", raising=False)
    memory = Container(backend="memory")
    with TestClient(create_app(memory, read_token="read", write_token="write")) as client:
        assert client.post(MEMBERS, json={}).status_code == 404
    with pytest.raises(ValueError, match="requires PostgreSQL"):
        create_app(memory, read_token="read", write_token="write", enable_tenant_club=True)


@pytest.mark.postgres
def test_club_api_isolates_consent_activity_reporting_audit_and_outbox(postgres_url, monkeypatch):
    container = Container(postgres_url)
    session = container.database_provider.session
    container.unit_of_work.run(lambda: create_tenant_schema(session))
    container.unit_of_work.run(lambda: create_tenant_club_schema(session))
    ta, tb = uuid4(), uuid4()
    writer_a, owner_a = identity(ta, "writer"), identity(ta, "owner")
    writer_b, owner_b = identity(tb, "writer"), identity(tb, "owner")
    monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES", json.dumps([writer_a, owner_a, writer_b, owner_b]))
    audit_a = PostgresTenantRepository(session, TenantContext(ta, UUID(writer_a["id"])))
    audit_b = PostgresTenantRepository(session, TenantContext(tb, UUID(writer_b["id"])))
    gateway_calls = []
    original_execute = container.ai_gateway.execute

    def record_gateway_request(request):
        gateway_calls.append((request.tenant_id, request.actor_id, set(request.context)))
        return original_execute(request)

    monkeypatch.setattr(container.ai_gateway, "execute", record_gateway_request)
    mobile = "۰۹۰۰۰۰۰۰۰۰۴"
    with TestClient(create_app(container, enable_tenant_club=True)) as client:
        for consent in ({}, {"consent": False}, {"consent": "true"}):
            rejected = client.post(MEMBERS, json={"mobile": mobile, **consent}, headers=headers(writer_a))
            assert rejected.status_code == 422
        assert client.post(LOOKUP, json={"mobile": mobile}, headers=headers(writer_a)).status_code == 404
        enrolled = client.post(MEMBERS, json={"mobile": mobile, "consent": True, "policy_version": "sandbox-v1", "operation_id": str(uuid4()), "first_name": "ساختگی"},
                               headers=headers(writer_a, tb))
        assert enrolled.status_code == 200
        member_a = enrolled.json()["member_id"]
        assert "mobile" not in enrolled.json()
        assert client.post(MEMBERS, json={"mobile": mobile, "consent": True, "policy_version": "sandbox-v1", "operation_id": str(uuid4())},
                           headers=headers(writer_a)).json()["member_id"] == member_a
        assert client.post(LOOKUP, json={"mobile": mobile}, headers=headers(writer_b, ta)).status_code == 404
        assert client.post(MEMBERS, json={"mobile": mobile, "consent": True, "policy_version": "sandbox-v1", "operation_id": str(uuid4())},
                           headers=headers(owner_a)).status_code == 403
        path_a = f"{MEMBERS}/{member_a}/activities"
        event_a = str(uuid4())
        denied_foreign = client.post(path_a, json={"activity_id": event_a, "kind": "purchase"},
                                     headers=headers(writer_b, ta))
        assert denied_foreign.status_code == 404
        purchase = client.post(path_a, json={"activity_id": event_a, "kind": "purchase"},
                               headers=headers(writer_a))
        assert purchase.status_code == 200
        assert client.post(path_a, json={"activity_id": event_a, "kind": "purchase"},
                           headers=headers(writer_a)).json() == purchase.json()
        assert client.post(path_a, json={"activity_id": event_a, "kind": "visit"},
                           headers=headers(writer_a)).status_code == 409
        visit = client.post(path_a, json={"activity_id": str(uuid4()), "kind": "visit"},
                            headers=headers(writer_a))
        assert visit.status_code == 200
        denied_report = client.get(REPORT, params=REPORT_DATES, headers=headers(writer_a))
        assert denied_report.status_code == 403
        rb = client.get(REPORT, params=REPORT_DATES, headers=headers(owner_b, ta))
        assert rb.status_code == 200
        assert [rb.json()[key] for key in ("new_members", "purchases", "visits", "returning_members")] == [0, 0, 0, 0]
        b_signup = client.post(MEMBERS, json={"mobile": mobile, "consent": True, "policy_version": "sandbox-v1", "operation_id": str(uuid4())}, headers=headers(writer_b))
        assert b_signup.status_code == 200
        member_b = b_signup.json()["member_id"]
        assert member_a != member_b
        assert client.post(f"{MEMBERS}/{member_b}/activities", json={"activity_id": event_a, "kind": "visit"},
                           headers=headers(writer_b)).status_code == 200
        ra = client.get(REPORT, params=REPORT_DATES, headers=headers(owner_a, tb))
        assert ra.status_code == 200
        assert [ra.json()[key] for key in ("new_members", "purchases", "visits", "returning_members")] == [1, 1, 1, 0]
        rb = client.get(REPORT, params=REPORT_DATES, headers=headers(owner_b))
        assert [rb.json()[key] for key in ("new_members", "purchases", "visits", "returning_members")] == [1, 0, 1, 0]
        denied_suggestion = client.get(RECOMMENDATION, params=REPORT_DATES, headers=headers(writer_a))
        assert denied_suggestion.status_code == 403
        for owner, other, expected in ((owner_a, tb, 0), (owner_b, ta, 0)):
            suggestion = client.get(RECOMMENDATION, params=REPORT_DATES, headers=headers(owner, other))
            assert suggestion.status_code == 200
            assert suggestion.json()["returning_members"] == expected
            assert suggestion.headers["X-AI-Source"] == "rule_based"
            assert suggestion.headers["X-AI-Fallback-Reason"] == "live_model_disabled"
        invalid = client.get(RECOMMENDATION, params={"from_date": "2030-01-02", "to_date": "2030-01-01"},
                             headers=headers(owner_a))
        assert invalid.status_code == 422
        assert client.post("/v1/customer-club/members/lookup", json={"mobile": mobile},
                           headers=headers(writer_a)).status_code == 403

    enrolled_id = UUID(enrolled.headers["X-Request-ID"])
    denied_report_id = UUID(denied_report.headers["X-Request-ID"])
    assert audit_a.get_audit(enrolled_id) == {"actor_id": UUID(writer_a["id"]), "action": "member.enroll:allowed"}
    assert audit_a.get_audit(denied_report_id)["action"] == "report.aggregate:forbidden"
    assert audit_b.get_audit(enrolled_id) is None
    denied_suggestion_id = UUID(denied_suggestion.headers["X-Request-ID"])
    assert audit_a.get_audit(denied_suggestion_id)["action"] == "recommendation.read:forbidden"
    assert audit_b.get_audit(denied_suggestion_id) is None
    aggregate_fields = {"from_date", "to_date", "previous_from_date", "previous_to_date",
                        "reason", "returning_members", "previous_returning_members"}
    assert gateway_calls == [(ta, owner_a["id"], aggregate_fields),
                             (tb, owner_b["id"], aggregate_fields)]
    for tenant, expected in ((ta, 3), (tb, 2)):
        with session.cursor() as cursor:
            cursor.execute("SELECT request_id, payload FROM baios_tenant_outbox WHERE tenant_id = %s", (tenant,))
            rows = cursor.fetchall()
        assert len(rows) == expected
        assert all("mobile" not in row["payload"] for row in rows)
        assert any(row["request_id"] == enrolled_id for row in rows) is (tenant == ta)


@pytest.mark.postgres
def test_returning_member_requires_prior_tehran_day_in_same_store(postgres_url):
    from datetime import date

    from application.use_cases.customer_club import CustomerClub
    from infrastructure.tenancy.customer_club import PostgresTenantClubRepository, TenantClubOutbox

    core = Container(postgres_url)
    session = core.database_provider.session
    core.unit_of_work.run(lambda: create_tenant_schema(session))
    core.unit_of_work.run(lambda: create_tenant_club_schema(session))
    a, b, member = uuid4(), uuid4(), uuid4()

    def seed():
        with session.cursor() as cur:
            for tenant in (a, b):
                cur.execute(
                    "INSERT INTO baios_tenant_club_members VALUES (%s,%s,%s,NULL,%s)",
                    (tenant, member, "+989000000063", "2026-12-16T00:00:00Z"),
                )
                for instant in ("2026-12-17T20:31:00Z", "2026-12-17T20:32:00Z"):
                    cur.execute(
                        "INSERT INTO baios_tenant_club_activities VALUES (%s,%s,%s,'visit',%s)",
                        (tenant, uuid4(), member, instant),
                    )
            cur.execute(
                "INSERT INTO baios_tenant_club_activities VALUES (%s,%s,%s,'visit',%s)",
                (a, uuid4(), member, "2026-12-17T20:29:00Z"),
            )

    core.unit_of_work.run(seed)
    day = date(2026, 12, 18)
    for tenant, expected in ((a, 1), (b, 0)):
        repo = PostgresTenantClubRepository(session, TenantContext(tenant, uuid4()))
        club = CustomerClub(repo, core.unit_of_work, TenantClubOutbox(repo.scope, tenant))
        assert club.report(day, day).returning_members == expected
        assert club.report(day.replace(day=17), day).returning_members == expected
