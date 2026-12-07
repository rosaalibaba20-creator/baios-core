"""Current-main reconciliation of #146/#147/#148; synthetic fixtures only."""
import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from bootstrap.container import Container
from presentation.http_api import create_app
from infrastructure.tenancy.postgres import create_tenant_schema
from infrastructure.tenancy.customer_club import create_tenant_club_schema
from presentation.tenant_club_api import MEMBERS, REPORT


@pytest.mark.postgres
def test_scoped_club_and_legacy_boundaries_coexist(postgres_url, monkeypatch):
    core = Container(postgres_url)
    session = core.database_provider.session
    core.unit_of_work.run(lambda: create_tenant_schema(session))
    core.unit_of_work.run(lambda: create_tenant_club_schema(session))
    ta, tb = str(uuid4()), str(uuid4())
    actors = [{"id": str(uuid4()), "kind": "user", "role": role,
               "tenant_id": tenant, "token": "synthetic-" + str(uuid4())}
              for tenant, role in [(ta, "writer"), (tb, "owner")]]
    monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES", json.dumps(actors))
    writer, owner = [{"Authorization": "Bearer " + a["token"]} for a in actors]
    with TestClient(create_app(core, enable_tenant_club=True)) as client:
        assert client.get("/v1/contracts?contract_id=missing", headers=writer).status_code == 403
        assert client.post("/v1/customer-club/members", json={"mobile": "09000000001", "consent": True, "policy_version": "sandbox-v1", "operation_id": str(uuid4())}, headers=writer).status_code == 403
        assert client.post(MEMBERS, json={"mobile": "09000000001", "consent": False}, headers=writer).status_code == 422
        assert client.post(MEMBERS, json={"mobile": "09000000001", "consent": True, "policy_version": "sandbox-v1", "operation_id": str(uuid4())}, headers=writer).status_code == 200
        report = client.get(REPORT, params={"from_date": "2020-01-01", "to_date": "2090-01-01"}, headers={**owner, "X-Tenant-ID": ta})
        assert report.status_code == 200
        assert report.json()["new_members"] == 0
