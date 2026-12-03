import json
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from bootstrap.container import Container
from presentation.app_factory_api import AppFactoryEntitlement, PREVIEW_PATH
from presentation.http_api import create_app


@pytest.fixture
def setup_factory(monkeypatch):
    tenants = [uuid4(), uuid4(), uuid4()]
    identities = [
        {"id": str(uuid4()), "kind": "user", "role": role,
         "tenant_id": str(tenants[index]), "token": token}
        for index, role, token in [(0, "owner", "owner-a"), (1, "owner", "owner-b"),
                                  (0, "writer", "writer-a"), (2, "owner", "owner-c")]
    ]
    identities += [{"id": "legacy", "kind": "user", "role": "owner", "token": "legacy-owner"},
                   {"id": str(uuid4()), "kind": "service", "role": "writer",
                    "tenant_id": str(tenants[0]), "token": "service-a"}]
    monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES", json.dumps(identities))
    grants = {
        tenants[0]: AppFactoryEntitlement("retail", frozenset({"customer_club"})),
        tenants[1]: AppFactoryEntitlement("studio", frozenset({"customer_club", "booking"}), "pro"),
    }
    return tenants, grants


def payload(**changes):
    return dict(brand_name="بوتیک نمونه", brand_color="#237B68",
                capabilities=["customer_club"]) | changes


def post(client, token=None, body=None, **headers):
    if token is not None:
        headers["Authorization"] = "Bearer " + token
    return client.post(PREVIEW_PATH, json=payload() if body is None else body, headers=headers)


@pytest.mark.parametrize("backend", ["memory", pytest.param("postgres", marks=pytest.mark.postgres)])
def test_preview_uses_server_scope_and_audit(backend, request, setup_factory):
    tenants, grants = setup_factory
    c = Container(backend="memory") if backend == "memory" else Container(request.getfixturevalue("postgres_url"))
    with TestClient(create_app(c, app_factory_entitlements=grants)) as client:
        a = post(client, "owner-a", **{"X-Tenant-ID": str(tenants[1])})
        assert a.status_code == 200, a.text
        assert a.json()["status"] == "preview_only"
        assert a.json()["manifest"]["tenant_id"] == str(tenants[0])
        assert a.json()["manifest"]["plan"] == "free"
        assert a.headers["Cache-Control"] == "no-store"
        audit = c.repository_provider.access_audit_repository
        row = audit.get_by_request_id(UUID(a.headers["X-Request-ID"]))
        assert (row.action, row.decision, row.http_status) == ("app_factory.preview", "allowed", 200)
        b = post(client, "owner-b", payload(capabilities=["customer_club", "booking"]))
        assert b.status_code == 200
        assert b.json()["manifest"]["tenant_id"] == str(tenants[1])
        assert b.json()["manifest"]["plan"] == "pro"
        for token in ("writer-a", "legacy-owner", "owner-c", "service-a"):
            denied = post(client, token)
            assert denied.status_code == 403
            row = audit.get_by_request_id(UUID(denied.headers["X-Request-ID"]))
            assert (row.action, row.decision) == ("app_factory.preview", "forbidden")
        assert post(client).status_code == 401
        assert client.get("/v1/contracts?contract_id=missing",
                          headers={"Authorization": "Bearer owner-a"}).status_code == 403


@pytest.mark.parametrize("change", [
    {"tenant_id": str(uuid4())}, {"plan": "pro"}, {"domain_pack": "studio"},
    {"app_id": str(uuid4())}, {"capabilities": ["customer_club", "catalog"]},
    {"ad_slots": ["home_partner"]}, {"publisher_opt_in": "true"},
    {"brand_color": "invalid"},
])
def test_reject_client_authority_and_invalid_manifest(setup_factory, change):
    _, grants = setup_factory
    with TestClient(create_app(Container(backend="memory"), app_factory_entitlements=grants)) as client:
        assert post(client, "owner-a", payload(**change)).status_code == 422


def test_ad_policy_and_default_disabled(setup_factory):
    _, grants = setup_factory
    c = Container(backend="memory")
    with TestClient(create_app(c)) as client:
        assert post(client, "owner-a").status_code == 404
    with TestClient(create_app(c, app_factory_entitlements=grants)) as client:
        body = payload(publisher_opt_in=True, ad_slots=["home_partner"])
        assert post(client, "owner-a", body).status_code == 200
        assert post(client, "owner-b", body).status_code == 422
