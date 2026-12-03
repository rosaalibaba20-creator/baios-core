import json
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from bootstrap.container import Container
from presentation.http_api import create_app
from presentation.sandbox_identity import configured_identities

TENANT_A = "a9000000-0000-4000-8000-000000000001"
TENANT_B = "b9000000-0000-4000-8000-000000000002"
ACTOR_A = "c9000000-0000-4000-8000-000000000003"
ACTOR_B = "d9000000-0000-4000-8000-000000000004"
ACTOR_SERVICE = "e9000000-0000-4000-8000-000000000005"

WRITER = {"id": ACTOR_A, "kind": "user", "role": "writer", "token": "synthetic-writer", "tenant_id": TENANT_A}
OWNER = {"id": ACTOR_B, "kind": "user", "role": "owner", "token": "synthetic-owner", "tenant_id": TENANT_B}
SERVICE = {"id": ACTOR_SERVICE, "kind": "service", "role": "writer", "token": "synthetic-service", "tenant_id": TENANT_A}
LEGACY = {"id": "legacy-reader", "kind": "user", "role": "reader", "token": "synthetic-legacy"}


def check(client, tenant, action, actor=None, **headers):
    if actor is not None:
        headers["Authorization"] = f"Bearer {actor['token']}"
    return client.get(f"/v1/sandbox/tenants/{tenant}/permissions/{action}", headers=headers)


@pytest.mark.parametrize("backend", ["memory", pytest.param("postgres", marks=pytest.mark.postgres)])
def test_tenant_access_uses_authenticated_scope_and_audits_a_deny(backend, request, monkeypatch):
    container = Container(backend="memory") if backend == "memory" else Container(request.getfixturevalue("postgres_url"))
    monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES", json.dumps([WRITER, OWNER, SERVICE, LEGACY]))
    audit = container.repository_provider.access_audit_repository
    with TestClient(create_app(container)) as client:
        allowed = check(client, TENANT_A, "member.enroll", WRITER, **{"X-Tenant-ID": TENANT_B})
        assert (allowed.status_code, allowed.content) == (204, b"")
        assert allowed.headers["Cache-Control"] == "no-store"
        row = audit.get_by_request_id(UUID(allowed.headers["X-Request-ID"]))
        assert (row.action, row.actor_id, row.decision, row.http_status) == ("tenant_authorize", ACTOR_A, "allowed", 204)

        foreign = check(client, TENANT_B, "member.enroll", WRITER, **{"X-Tenant-ID": TENANT_B})
        assert (foreign.status_code, foreign.json()) == (403, {"detail": "tenant_access_denied"})
        row = audit.get_by_request_id(UUID(foreign.headers["X-Request-ID"]))
        assert (row.action, row.actor_id, row.decision) == ("tenant_authorize", ACTOR_A, "forbidden")
        assert check(client, TENANT_B, "report.aggregate", OWNER).status_code == 204
        for tenant, action, actor in (
            (TENANT_A, "report.aggregate", WRITER), (TENANT_B, "member.enroll", OWNER),
            (TENANT_A, "member.lookup", SERVICE), (TENANT_A, "member.lookup", LEGACY),
            (TENANT_A, "unknown", WRITER), ("00000000-0000-0000-0000-000000000000", "member.lookup", WRITER),
        ):
            denied = check(client, tenant, action, actor)
            assert (denied.status_code, denied.json()) == (403, {"detail": "tenant_access_denied"})
        assert check(client, TENANT_A, "member.lookup").status_code == 401
        writer_headers = {"Authorization": "Bearer synthetic-writer"}
        assert client.get("/v1/contracts?contract_id=missing", headers=writer_headers).status_code == 403
        assert client.post("/v1/customer-club/members/lookup", json={"mobile": "09000000000"},
                           headers=writer_headers).status_code == 403
        assert client.get(
            "/v1/contracts?contract_id=missing", headers={"Authorization": "Bearer synthetic-legacy"},
        ).status_code == 404


@pytest.mark.parametrize("tenant", [None, 1, "not-a-uuid", "00000000-0000-0000-0000-000000000000"])
def test_invalid_tenant_configuration_fails_without_echoing_input(tenant):
    with pytest.raises(RuntimeError, match="Invalid BAIOS Sandbox tenant scope") as exc:
        configured_identities(json.dumps([{**WRITER, "tenant_id": tenant}]))
    assert WRITER["token"] not in str(exc.value)


def test_scoped_actor_requires_nonzero_uuid_and_rejects_duplicate_canonical_id():
    with pytest.raises(RuntimeError, match="Invalid BAIOS Sandbox tenant scope"):
        configured_identities(json.dumps([{**WRITER, "id": "legacy-id"}]))
    with pytest.raises(RuntimeError, match="distinct"):
        configured_identities(json.dumps([WRITER, {**WRITER, "id": ACTOR_A.upper(), "token": "different-token"}]))
