from uuid import uuid4

import pytest
from psycopg.errors import ForeignKeyViolation

from bootstrap.container import Container
from infrastructure.tenancy.postgres import (
    PostgresTenantRepository,
    create_tenant_schema,
    rollback_empty_tenant_schema,
)
from shared.tenant_context import TenantContext
from shared.tenant_resource_scope import TenantResourceKey


@pytest.mark.postgres
def test_opt_in_tenant_schema_rolls_back_empty_without_removing_legacy_tables(postgres_url):
    container = Container(postgres_url)
    session = container.database_provider.session
    with pytest.raises(RuntimeError, match="active transaction"):
        create_tenant_schema(session)
    container.unit_of_work.run(lambda: create_tenant_schema(session))
    container.unit_of_work.run(lambda: rollback_empty_tenant_schema(session))
    assert container.database_provider.is_ready()
    with session.cursor() as cursor:
        cursor.execute("SELECT to_regclass('baios_tenant_resources') AS table_name")
        assert cursor.fetchone()["table_name"] is None
    container.unit_of_work.run(lambda: create_tenant_schema(session))


@pytest.mark.postgres
def test_two_tenants_isolate_resource_writes_outbox_and_audit(postgres_url):
    container = Container(postgres_url)
    session, transact = container.database_provider.session, container.unit_of_work.run
    transact(lambda: create_tenant_schema(session))
    tenant_a, tenant_b = TenantContext(uuid4(), uuid4()), TenantContext(uuid4(), uuid4())
    repo_a, repo_b = PostgresTenantRepository(session, tenant_a), PostgresTenantRepository(session, tenant_b)
    resource_id, event_id, request_id = uuid4(), uuid4(), uuid4()
    key_a, key_b = TenantResourceKey(tenant_a.tenant_id, resource_id), TenantResourceKey(tenant_b.tenant_id, resource_id)

    def persist(repo, key, value):
        repo.insert_resource(key, {"synthetic": value})
        repo.add_outbox_event(key, event_id, value)
        repo.record_audit(request_id, value)

    transact(lambda: persist(repo_a, key_a, "a"))
    assert repo_b.get_resource(key_b) is None
    assert repo_b.get_outbox_event(event_id) is None
    assert repo_b.get_audit(request_id) is None
    assert repo_b.update_resource(key_b, {"synthetic": "unexpected"}) is False
    with pytest.raises(PermissionError):
        repo_b.get_resource(key_a)
    with pytest.raises(PermissionError):
        repo_b.update_resource(key_a, {})
    with pytest.raises(ForeignKeyViolation):
        transact(lambda: repo_b.add_outbox_event(key_b, event_id, "b"))

    transact(lambda: persist(repo_b, key_b, "b"))
    assert repo_b.update_resource(key_b, {"synthetic": "updated-b"}) is True
    assert repo_a.get_resource(key_a) == {"synthetic": "a"}
    assert repo_b.get_resource(key_b) == {"synthetic": "updated-b"}
    assert repo_a.get_outbox_event(event_id) == {"resource_id": resource_id, "event_type": "a"}
    assert repo_b.get_outbox_event(event_id) == {"resource_id": resource_id, "event_type": "b"}
    assert repo_a.get_audit(request_id) == {"actor_id": tenant_a.actor_id, "action": "a"}
    assert repo_b.get_audit(request_id) == {"actor_id": tenant_b.actor_id, "action": "b"}
    with pytest.raises(RuntimeError, match="nonempty"):
        transact(lambda: rollback_empty_tenant_schema(session))
    assert repo_a.get_outbox_event(event_id)["event_type"] == "a"


@pytest.mark.postgres
def test_resource_outbox_and_audit_rollback_together(postgres_url):
    container = Container(postgres_url)
    session, transact = container.database_provider.session, container.unit_of_work.run
    transact(lambda: create_tenant_schema(session))
    context = TenantContext(uuid4(), uuid4())
    repo = PostgresTenantRepository(session, context)
    key = TenantResourceKey(context.tenant_id, uuid4())
    event_id, request_id = uuid4(), uuid4()

    def write(fail):
        repo.insert_resource(key, {"synthetic": "transaction"})
        repo.add_outbox_event(key, event_id, "resource.created")
        repo.record_audit(request_id, "create")
        if fail:
            raise RuntimeError("synthetic rollback")

    with pytest.raises(RuntimeError, match="synthetic rollback"):
        transact(lambda: write(True))
    assert repo.get_resource(key) is None
    assert repo.get_outbox_event(event_id) is None
    assert repo.get_audit(request_id) is None

    transact(lambda: write(False))
    assert repo.get_resource(key) == {"synthetic": "transaction"}
    assert repo.get_outbox_event(event_id)["event_type"] == "resource.created"
    assert repo.get_audit(request_id) == {"actor_id": context.actor_id, "action": "create"}
