"""Scoped activity history: same read grant as lookup, hidden after D02.

The tenant-club API had no history route while the single-shop UI shows
the latest 25 activities. History reuses the existing ``member.lookup``
grant (reader/writer; owner denied exactly as for lookup) instead of
inventing a new policy grant. Operator audit distinguishes it as
``tenant_club_activity_history`` and tenant audit as ``activity.history``.
Synthetic identities and member data only.
"""

import json
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from application.use_cases.customer_club import MemberNotFound
from application.use_cases.tenant_consent import TenantConsent
from bootstrap.container import Container
from infrastructure.tenancy.customer_club import create_tenant_club_schema
from infrastructure.tenancy.postgres import PostgresTenantRepository, create_tenant_schema
from presentation.http_api import create_app
from presentation.tenant_club_api import ACTIVITIES, LOOKUP, MEMBERS, WITHDRAW
from shared.tenant_context import TenantContext


class _Cursor:
    def __init__(self, rows):
        self._rows = iter(rows)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, *args):
        pass

    def fetchone(self):
        return next(self._rows)


class _UnitOfWork:
    def is_active(self):
        return True

    def run(self, operation):
        return operation()


class _Club:
    def __init__(self, decision, member_exists=True):
        self.unit_of_work = _UnitOfWork()
        self.history_calls = []
        rows = [{"member_id": uuid4()}] if member_exists else [None]
        if member_exists:
            rows.append({"decision": decision} if decision else None)
        shared = iter(rows)
        session = type("Session", (), {"cursor": lambda _self: _Cursor(shared)})()
        self.repository = type(
            "Repository", (), {"session": session, "tenant_id": uuid4()}
        )()

    def history(self, member_id, *, limit, offset):
        self.history_calls.append((member_id, limit, offset))
        return ["synthetic-activity"]


@pytest.mark.parametrize("decision", ["withdrawn", None])
def test_history_hidden_without_current_grant(decision):
    club = _Club(decision)
    with pytest.raises(MemberNotFound):
        TenantConsent(club).history(uuid4(), limit=25, offset=0)
    assert club.history_calls == []


def test_history_unknown_member_is_not_found():
    club = _Club("granted", member_exists=False)
    with pytest.raises(MemberNotFound):
        TenantConsent(club).history(uuid4(), limit=25, offset=0)
    assert club.history_calls == []


def test_history_returns_activities_with_current_grant():
    club = _Club("granted")
    member_id = uuid4()
    assert TenantConsent(club).history(member_id, limit=25, offset=0) == [
        "synthetic-activity"
    ]
    assert club.history_calls == [(member_id, 25, 0)]


def _identity(tenant, role):
    return {"id": str(uuid4()), "kind": "user", "role": role,
            "tenant_id": str(tenant), "token": f"synthetic-{uuid4()}"}


def _headers(actor):
    return {"Authorization": f"Bearer {actor['token']}"}


@pytest.mark.postgres
def test_scoped_history_permissions_isolation_withdrawal_and_audit(
    postgres_url, monkeypatch,
):
    container = Container(postgres_url)
    session = container.database_provider.session
    container.unit_of_work.run(lambda: create_tenant_schema(session))
    container.unit_of_work.run(lambda: create_tenant_club_schema(session))
    tenant_a, tenant_b = uuid4(), uuid4()
    writer_a = _identity(tenant_a, "writer")
    reader_a = _identity(tenant_a, "reader")
    owner_a = _identity(tenant_a, "owner")
    writer_b = _identity(tenant_b, "writer")
    monkeypatch.setenv(
        "BAIOS_SANDBOX_IDENTITIES",
        json.dumps([writer_a, reader_a, owner_a, writer_b]),
    )
    access_audit = container.repository_provider.access_audit_repository
    tenant_audit = PostgresTenantRepository(
        session, TenantContext(tenant_a, UUID(writer_a["id"]))
    )
    mobile = "۰۹۰۰۰۰۰۰۰۰۹"

    with TestClient(create_app(container, enable_tenant_club=True)) as client:
        enrolled = client.post(
            MEMBERS,
            json={"mobile": mobile, "consent": True, "policy_version": "sandbox-v1",
                  "operation_id": str(uuid4()), "first_name": "ساختگی"},
            headers=_headers(writer_a),
        )
        assert enrolled.status_code == 200
        member_id = enrolled.json()["member_id"]
        path = ACTIVITIES.format(member_id=member_id)
        for kind in ("purchase", "visit"):
            recorded = client.post(
                path,
                json={"activity_id": str(uuid4()), "kind": kind},
                headers=_headers(writer_a),
            )
            assert recorded.status_code == 200
        # Recording keeps its own operator-audit action after the
        # (path, method) split that history required.
        recorded_record = access_audit.get_by_request_id(
            UUID(recorded.headers["X-Request-ID"])
        )
        assert recorded_record.action == "tenant_club_record_activity"
        assert recorded_record.http_status == 200

        history = client.get(path, params={"limit": 25}, headers=_headers(writer_a))
        assert history.status_code == 200
        assert [entry["kind"] for entry in history.json()] == ["visit", "purchase"]
        assert all(entry["member_id"] == member_id for entry in history.json())
        page = client.get(
            path, params={"limit": 1, "offset": 1}, headers=_headers(reader_a)
        )
        assert page.status_code == 200
        assert [entry["kind"] for entry in page.json()] == ["purchase"]

        # Existing policy, unchanged: the owner has no member read grant.
        denied_owner = client.get(path, headers=_headers(owner_a))
        assert denied_owner.status_code == 403
        assert denied_owner.json() == {"detail": "tenant_access_denied"}
        # Another tenant cannot see the member or the history at all.
        foreign = client.get(path, headers=_headers(writer_b))
        assert foreign.status_code == 404
        assert foreign.json() == {"detail": "club_member_not_found"}
        unknown = client.get(
            ACTIVITIES.format(member_id=uuid4()), headers=_headers(writer_a)
        )
        assert unknown.status_code == 404
        assert client.get(
            path, params={"limit": 0}, headers=_headers(writer_a)
        ).status_code == 422

        history_record = access_audit.get_by_request_id(
            UUID(history.headers["X-Request-ID"])
        )
        assert history_record.action == "tenant_club_activity_history"
        assert history_record.decision == "allowed"
        assert history_record.http_status == 200
        assert tenant_audit.get_audit(UUID(history.headers["X-Request-ID"])) == {
            "actor_id": UUID(writer_a["id"]), "action": "activity.history:allowed",
        }
        denied_record = access_audit.get_by_request_id(
            UUID(denied_owner.headers["X-Request-ID"])
        )
        assert denied_record.action == "tenant_club_activity_history"
        assert denied_record.decision == "forbidden"
        assert denied_record.http_status is None
        assert tenant_audit.get_audit(
            UUID(denied_owner.headers["X-Request-ID"])
        )["action"] == "activity.history:forbidden"

        withdrawn = client.post(
            WITHDRAW.format(member_id=member_id),
            json={"operation_id": str(uuid4())},
            headers=_headers(writer_a),
        )
        assert withdrawn.status_code == 204
        # D02: after withdrawal, history and lookup hide the member.
        hidden_history = client.get(path, headers=_headers(writer_a))
        assert hidden_history.status_code == 404
        assert hidden_history.json() == {"detail": "club_member_not_found"}
        assert client.post(
            LOOKUP, json={"mobile": mobile}, headers=_headers(writer_a)
        ).status_code == 404
