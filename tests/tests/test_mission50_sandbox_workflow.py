import json
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

from bootstrap.container import Container
from domains.workflow_lifecycle import WorkflowState as State
from infrastructure.outcome_identity_gateway import OutcomeIdentityGateway
from infrastructure.sandbox_workflow import SandboxWorkflow
from presentation.sandbox_identity import configured_identities


def registry():
    return configured_identities(json.dumps([
        {"id": name, "kind": "user", "role": role, "token": f"synthetic-{name}"}
        for name, role in (("owner-a", "owner"), ("owner-b", "owner"), ("seller", "writer"), ("reviewer", "reader"))
    ]))


def connected(url, tenant):
    container = Container(url)
    return container, OutcomeIdentityGateway(container, registry(), tenant)


@pytest.mark.postgres
def test_distinct_approval_and_restart_commit_exactly_one_receipt(postgres_url, monkeypatch):
    monkeypatch.setenv("BAIOS_IN05_SYNTHETIC_ONLY", "1")
    tenant, workflow, ref = uuid4(), uuid4(), uuid4()
    core, gateway = connected(postgres_url, tenant)
    core.unit_of_work.run(gateway.resolve("synthetic-owner-a").init)
    engine = SandboxWorkflow(gateway)
    engine.initialize("synthetic-owner-a")
    with pytest.raises(ValueError, match="action denied"):
        engine.create("synthetic-owner-a", workflow, ref, action="external_tool")
    assert engine.create("synthetic-owner-a", workflow, ref) is State.DRAFT
    assert engine.create("synthetic-owner-a", workflow, ref) is State.DRAFT
    assert engine.submit("synthetic-owner-a", workflow) is State.AWAITING_APPROVAL
    with pytest.raises(PermissionError, match="Independent"):
        engine.approve("synthetic-owner-a", workflow)
    with pytest.raises(PermissionError, match="Denied"):
        engine.approve("synthetic-seller", workflow)
    with pytest.raises(ValueError, match="transition denied"):
        engine.execute("synthetic-owner-b", workflow)
    assert engine.approve("synthetic-owner-b", workflow) is State.APPROVED
    assert engine.claim("synthetic-owner-b", workflow) is State.RUNNING

    # A process interruption after the DB effect must roll back that effect.
    def interrupted(actor, cursor, row):
        SandboxWorkflow._write_receipt(actor, cursor, row)
        raise RuntimeError("synthetic worker interruption")
    with monkeypatch.context() as crash:
        crash.setattr(engine, "_write_receipt", interrupted)
        with pytest.raises(RuntimeError, match="interruption"):
            engine.complete("synthetic-owner-b", workflow)
    with core.database_provider.session.cursor() as cursor:
        cursor.execute("SELECT count(*) AS n FROM baios_sandbox_workflow_receipt")
        assert cursor.fetchone()["n"] == 0
        cursor.execute("SELECT state FROM baios_sandbox_workflow WHERE tenant = %s AND id = %s", (tenant, workflow))
        assert cursor.fetchone()["state"] == "running"

    def resume():
        _, new_gateway = connected(postgres_url, tenant)
        return SandboxWorkflow(new_gateway).execute("synthetic-owner-b", workflow)

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: resume(), range(2)))
    assert results == [State.SUCCEEDED, State.SUCCEEDED]
    assert resume() is State.SUCCEEDED
    with core.database_provider.session.cursor() as cursor:
        cursor.execute(
            "SELECT source_ref FROM baios_sandbox_workflow_receipt WHERE tenant = %s AND workflow = %s",
            (tenant, workflow),
        )
        assert cursor.fetchall() == [{"source_ref": ref}]
        cursor.execute("""
            SELECT state, actor FROM baios_sandbox_workflow_audit
            WHERE tenant = %s AND workflow = %s
        """, (tenant, workflow))
        actors = {row["state"]: row["actor"] for row in cursor.fetchall()}
    assert set(actors) == {"draft", "awaiting_approval", "approved", "running", "succeeded"}
    assert actors["draft"] != actors["approved"]
    assert actors["approved"] == actors["succeeded"]

    _, foreign = connected(postgres_url, uuid4())
    with pytest.raises(PermissionError, match="organization mismatch"):
        SandboxWorkflow(foreign).execute("synthetic-owner-b", workflow)
    with pytest.raises(PermissionError, match="Authentication required"):
        engine.execute("not-issued", workflow)


@pytest.mark.postgres
def test_stop_is_terminal_and_cannot_emit_receipt(postgres_url, monkeypatch):
    monkeypatch.setenv("BAIOS_IN05_SYNTHETIC_ONLY", "1")
    core, gateway = connected(postgres_url, uuid4())
    core.unit_of_work.run(gateway.resolve("synthetic-owner-a").init)
    engine = SandboxWorkflow(gateway)
    engine.initialize("synthetic-owner-a")
    cancelled, failed = uuid4(), uuid4()
    engine.create("synthetic-seller", cancelled, uuid4())
    assert engine.stop("synthetic-owner-a", cancelled) is State.CANCELLED
    engine.create("synthetic-seller", failed, uuid4())
    engine.submit("synthetic-seller", failed)
    engine.approve("synthetic-owner-a", failed)
    engine.claim("synthetic-owner-a", failed)
    assert engine.stop("synthetic-owner-a", failed) is State.FAILED
    for item in (cancelled, failed):
        with pytest.raises(ValueError, match="transition denied"):
            engine.execute("synthetic-owner-a", item)
    with core.database_provider.session.cursor() as cursor:
        cursor.execute("SELECT count(*) AS n FROM baios_sandbox_workflow_receipt")
        assert cursor.fetchone()["n"] == 0
