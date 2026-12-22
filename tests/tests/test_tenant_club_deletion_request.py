"""Deletion-request intake: recorded pending owner policy, never executed.

Recording a member's deletion request must not delete or anonymize member
rows, activities or consent history, and must not grant or withdraw
consent. Retention period and deletion execution stay owner decisions.
The route reuses the existing ``consent.withdraw`` writer grant; reader
and owner boundaries are unchanged. Synthetic identities and data only.
"""

import json
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from application.use_cases.customer_club import MemberNotFound
from application.use_cases.tenant_consent import (
    DELETION_REQUEST_PENDING,
    ConsentConflict,
    TenantConsent,
)
from bootstrap.container import Container
from infrastructure.tenancy.customer_club import (
    create_tenant_club_schema,
    upgrade_tenant_club_schema,
)
from infrastructure.tenancy.postgres import PostgresTenantRepository, create_tenant_schema
from presentation.http_api import create_app
from presentation.tenant_club_api import (
    ACTIVITIES,
    DELETION_REQUEST,
    LOOKUP,
    MEMBERS,
    WITHDRAW,
)
from shared.tenant_context import TenantContext


class _ScriptedCursor:
    """One shared cursor replaying (row, rowcount) per execute call."""

    def __init__(self, script, statements):
        self._script = script
        self._statements = statements
        self.rowcount = 0
        self._row = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, statement, params=None):
        self._statements.append(statement)
        self._row, self.rowcount = next(self._script)

    def fetchone(self):
        return self._row


class _UnitOfWork:
    def is_active(self):
        return True

    def run(self, operation):
        return operation()


class _Club:
    def __init__(self, script):
        self.unit_of_work = _UnitOfWork()
        self.statements = []
        shared = iter(script)
        session = type(
            "Session",
            (),
            {"cursor": lambda _self: _ScriptedCursor(shared, self.statements)},
        )()
        self.repository = type(
            "Repository", (), {"session": session, "tenant_id": uuid4()}
        )()


def test_request_recorded_pending_without_deleting_anything():
    member_id, actor_id = uuid4(), uuid4()
    club = _Club([({"member_id": member_id}, 1), (None, 0), (None, 1)])
    status = TenantConsent(club).request_deletion(
        member_id, uuid4(), actor_id, uuid4()
    )
    assert status == DELETION_REQUEST_PENDING == "pending_owner_policy"
    joined = "\n".join(club.statements).upper()
    assert "INSERT INTO BAIOS_TENANT_CLUB_DELETION_REQUESTS" in joined
    # The member-row lock legitimately uses FOR UPDATE; what must never
    # appear is a data-changing DELETE or UPDATE statement.
    assert "DELETE FROM" not in joined
    assert "UPDATE BAIOS" not in joined


def test_request_unknown_or_foreign_member_is_not_found():
    club = _Club([(None, 0)])
    with pytest.raises(MemberNotFound):
        TenantConsent(club).request_deletion(uuid4(), uuid4(), uuid4(), uuid4())
    assert len(club.statements) == 1  # lock lookup only, nothing recorded


def test_request_replay_is_idempotent_and_conflict_is_rejected():
    member_id, actor_id = uuid4(), uuid4()
    replay = _Club([
        ({"member_id": member_id}, 1),
        (None, 0),
        (None, 0),
        ({"member_id": member_id, "actor_id": actor_id,
          "status": DELETION_REQUEST_PENDING}, 1),
    ])
    assert TenantConsent(replay).request_deletion(
        member_id, uuid4(), actor_id, uuid4()
    ) == DELETION_REQUEST_PENDING

    conflict = _Club([
        ({"member_id": member_id}, 1),
        (None, 0),
        (None, 0),
        ({"member_id": uuid4(), "actor_id": actor_id,
          "status": DELETION_REQUEST_PENDING}, 1),
    ])
    with pytest.raises(ConsentConflict):
        TenantConsent(conflict).request_deletion(
            member_id, uuid4(), actor_id, uuid4()
        )


def test_request_reusing_consent_operation_is_conflict():
    member_id = uuid4()
    club = _Club([({"member_id": member_id}, 1), ({"operation_id": uuid4()}, 1)])
    with pytest.raises(ConsentConflict):
        TenantConsent(club).request_deletion(member_id, uuid4(), uuid4(), uuid4())
    joined = "\n".join(club.statements).upper()
    assert "INSERT INTO BAIOS_TENANT_CLUB_DELETION_REQUESTS" not in joined


def test_request_zero_operation_is_rejected_before_any_write():
    club = _Club([])
    with pytest.raises(ConsentConflict):
        TenantConsent(club).request_deletion(
            uuid4(), UUID(int=0), uuid4(), uuid4()
        )
    assert club.statements == []


def _identity(tenant, role):
    return {"id": str(uuid4()), "kind": "user", "role": role,
            "tenant_id": str(tenant), "token": f"synthetic-{uuid4()}"}


def _headers(actor):
    return {"Authorization": f"Bearer {actor['token']}"}


@pytest.mark.postgres
def test_scoped_deletion_request_intake_permissions_isolation_and_audit(
    postgres_url, monkeypatch,
):
    container = Container(postgres_url)
    session = container.database_provider.session
    container.unit_of_work.run(lambda: create_tenant_schema(session))
    container.unit_of_work.run(lambda: create_tenant_club_schema(session))
    # Legacy schema without the register upgrades in place, idempotently.
    container.unit_of_work.run(lambda: _drop_deletion_register(session))
    container.unit_of_work.run(lambda: upgrade_tenant_club_schema(session))
    container.unit_of_work.run(lambda: upgrade_tenant_club_schema(session))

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
    mobile = "۰۹۰۰۰۰۰۰۰۰۸"

    with TestClient(create_app(container, enable_tenant_club=True)) as client:
        enrollment_operation = str(uuid4())
        enrolled = client.post(
            MEMBERS,
            json={"mobile": mobile, "consent": True, "policy_version": "sandbox-v1",
                  "operation_id": enrollment_operation, "first_name": "ساختگی"},
            headers=_headers(writer_a),
        )
        assert enrolled.status_code == 200
        member_id = enrolled.json()["member_id"]
        path = DELETION_REQUEST.format(member_id=member_id)
        recorded = client.post(
            ACTIVITIES.format(member_id=member_id),
            json={"activity_id": str(uuid4()), "kind": "purchase"},
            headers=_headers(writer_a),
        )
        assert recorded.status_code == 200

        # Existing policy, unchanged: reader and owner cannot record it,
        # and another tenant cannot see the member at all.
        for actor in (reader_a, owner_a):
            denied = client.post(
                path, json={"operation_id": str(uuid4())}, headers=_headers(actor)
            )
            assert denied.status_code == 403
            assert denied.json() == {"detail": "tenant_access_denied"}
        foreign = client.post(
            path, json={"operation_id": str(uuid4())}, headers=_headers(writer_b)
        )
        assert foreign.status_code == 404
        assert foreign.json() == {"detail": "club_member_not_found"}
        unknown = client.post(
            DELETION_REQUEST.format(member_id=uuid4()),
            json={"operation_id": str(uuid4())},
            headers=_headers(writer_a),
        )
        assert unknown.status_code == 404

        operation_id = str(uuid4())
        accepted = client.post(
            path, json={"operation_id": operation_id}, headers=_headers(writer_a)
        )
        assert accepted.status_code == 202
        assert accepted.json() == {"status": "pending_owner_policy"}
        replay = client.post(
            path, json={"operation_id": operation_id}, headers=_headers(writer_a)
        )
        assert replay.status_code == 202
        assert replay.json() == {"status": "pending_owner_policy"}

        # Intake deletes nothing and changes no consent: the member, the
        # history and the lookup all survive exactly as before.
        assert client.post(
            LOOKUP, json={"mobile": mobile}, headers=_headers(writer_a)
        ).status_code == 200
        history = client.get(
            ACTIVITIES.format(member_id=member_id), headers=_headers(writer_a)
        )
        assert history.status_code == 200
        assert [entry["kind"] for entry in history.json()] == ["purchase"]

        # The same operation id for a different member is a conflict.
        other = client.post(
            MEMBERS,
            json={"mobile": "۰۹۰۰۰۰۰۰۰۰۷", "consent": True,
                  "policy_version": "sandbox-v1", "operation_id": str(uuid4())},
            headers=_headers(writer_a),
        )
        assert other.status_code == 200
        conflict = client.post(
            DELETION_REQUEST.format(member_id=other.json()["member_id"]),
            json={"operation_id": operation_id},
            headers=_headers(writer_a),
        )
        assert conflict.status_code == 409
        assert conflict.json() == {"detail": "consent_operation_conflict"}

        # A request can also be recorded after withdrawal, while D02
        # keeps hiding the member.
        withdrawal_operation = str(uuid4())
        withdrawn = client.post(
            WITHDRAW.format(member_id=member_id),
            json={"operation_id": withdrawal_operation},
            headers=_headers(writer_a),
        )
        assert withdrawn.status_code == 204
        after_withdrawal = client.post(
            path, json={"operation_id": str(uuid4())}, headers=_headers(writer_a)
        )
        assert after_withdrawal.status_code == 202
        assert client.post(
            LOOKUP, json={"mobile": mobile}, headers=_headers(writer_a)
        ).status_code == 404

        # B01: operation ids already spent in the consent ledger (enrollment
        # or withdrawal) cannot be replayed as a deletion request.
        for spent_operation in (enrollment_operation, withdrawal_operation):
            reused = client.post(
                path, json={"operation_id": spent_operation},
                headers=_headers(writer_a),
            )
            assert reused.status_code == 409
            assert reused.json() == {"detail": "consent_operation_conflict"}

        record = access_audit.get_by_request_id(
            UUID(accepted.headers["X-Request-ID"])
        )
        assert record.action == "tenant_club_deletion_request"
        assert record.decision == "allowed"
        assert record.http_status == 202
        assert tenant_audit.get_audit(UUID(accepted.headers["X-Request-ID"])) == {
            "actor_id": UUID(writer_a["id"]),
            "action": "member.deletion_request:allowed",
        }

    with session.cursor() as cursor:
        cursor.execute(
            "SELECT status, count(*) AS total FROM baios_tenant_club_deletion_requests "
            "WHERE tenant_id = %s GROUP BY status",
            (tenant_a,),
        )
        rows = cursor.fetchall()
    assert rows == [{"status": "pending_owner_policy", "total": 2}]


def _drop_deletion_register(session):
    with session.cursor() as cursor:
        cursor.execute("DROP TABLE baios_tenant_club_deletion_requests")
