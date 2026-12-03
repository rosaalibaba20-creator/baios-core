import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from bootstrap.container import Container
from infrastructure.outcome_identity_gateway import OutcomeIdentityGateway
from presentation.http_api import create_app
from presentation.sandbox_identity import configured_identities


@pytest.mark.postgres
def test_combined_sandbox_keeps_scoped_and_legacy_identity_boundaries(postgres_url, monkeypatch):
    monkeypatch.setenv("BAIOS_IN05_SYNTHETIC_ONLY", "1")
    tenant = str(uuid4())
    legacy = {"id": "legacy", "kind": "user", "role": "owner", "token": "synthetic-legacy"}
    scoped = {"id": str(uuid4()), "kind": "user", "role": "owner", "token": "synthetic-scoped",
              "tenant_id": tenant}
    source = json.dumps([legacy, scoped])
    monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES", source)
    core = Container(postgres_url)
    gateway = OutcomeIdentityGateway(core, configured_identities(source), tenant)
    assert gateway.resolve(legacy["token"]).role == "owner"
    with pytest.raises(PermissionError, match="scoped Outcome adapter"):
        gateway.resolve(scoped["token"])

    with TestClient(create_app(core, outcome_tenant=tenant, enable_tenant_club=True)) as client:
        paths = client.get("/openapi.json").json()["paths"]
        assert "/v1/sandbox/tenant-club/report" in paths
        assert "/v1/outcomes/experiments/{exp}" in paths
        rejected = client.get(f"/v1/outcomes/experiments/{uuid4()}", headers={"Authorization": "Bearer synthetic-scoped"})
        assert rejected.status_code == 403
        denied = client.get("/v1/contracts", headers={"Authorization": "Bearer synthetic-scoped"})
        assert denied.status_code == 403
