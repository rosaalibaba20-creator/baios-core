import json
from uuid import uuid4

import pytest

from bootstrap.container import Container
from infrastructure.outcome_identity_gateway import OutcomeIdentityGateway
from infrastructure.tenancy.synthetic_journey import ScopedOutcomeGateway
from presentation.sandbox_identity import configured_identities
from shared.tenant_context import TenantContext


@pytest.mark.postgres
def test_existing_legacy_organization_is_not_reclassified_by_scoped_startup(postgres_url, monkeypatch):
    monkeypatch.setenv("BAIOS_IN05_SYNTHETIC_ONLY", "1")
    tenant, actor = uuid4(), uuid4()
    registry = configured_identities(json.dumps([
        {"id": "legacy-owner", "kind": "user", "role": "owner", "token": "synthetic-legacy"},
        {"id": str(actor), "kind": "user", "role": "owner",
         "token": "synthetic-scoped", "tenant_id": str(tenant)},
    ]))
    core = Container(postgres_url)
    session, run = core.database_provider.session, core.unit_of_work.run
    legacy = OutcomeIdentityGateway(core, registry, tenant).resolve("synthetic-legacy")
    run(legacy.init)

    def previous_schema():
        with session.cursor() as cursor:
            cursor.execute("ALTER TABLE in05_single_organization DROP COLUMN scope_mode")

    run(previous_schema)
    run(lambda: legacy.gate("owner"))
    scoped = ScopedOutcomeGateway(core, registry, TenantContext(tenant, actor)).resolve("synthetic-scoped")
    with pytest.raises(PermissionError, match="scope mode"):
        run(scoped.init)
    run(lambda: legacy.gate("owner"))
    run(legacy.init)
    with session.cursor() as cursor:
        cursor.execute("SELECT tenant, scope_mode FROM in05_single_organization")
        assert cursor.fetchall() == [{"tenant": tenant, "scope_mode": "legacy"}]
    with pytest.raises(PermissionError, match="scope mode"):
        run(lambda: scoped.gate("owner"))
