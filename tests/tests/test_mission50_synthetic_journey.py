import json
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from bootstrap.container import Container
from domains.workflow_lifecycle import WorkflowState as State
from infrastructure import outcome_store
from infrastructure.in08_governed_handoff import initialize_handoff, integrate_synthetic_batch
from infrastructure.outcome_identity_gateway import OutcomeIdentityGateway
from infrastructure.synthetic_import_file import commit_file, preview_file
from infrastructure.synthetic_import_store import SyntheticImportStore
from infrastructure.tenancy.customer_club import create_tenant_club_schema
from infrastructure.tenancy.postgres import PostgresTenantRepository, create_tenant_schema
from infrastructure.tenancy.synthetic_journey import ScopedOutcomeGateway, SyntheticJourney
from presentation.http_api import create_app
from presentation.sandbox_identity import configured_identities
from presentation.tenant_club_api import MEMBERS, REPORT
from shared.tenant_context import TenantContext
from test_mission50_ingest_handoff import make_file
from test_mission50_tenant_club import REPORT_DATES, headers, identity


@pytest.mark.postgres
@pytest.mark.parametrize("extension", ["csv", "xlsx"])
def test_synthetic_tenant_journey_through_finance_delivery_workflow_report_and_audit(
    postgres_url, tmp_path, monkeypatch, extension,
):
    monkeypatch.setenv("BAIOS_IN05_SYNTHETIC_ONLY", "1")
    tenant_a, tenant_b = uuid4(), uuid4()
    seller, owner, foreign_seller, foreign_owner = (
        identity(tenant, role) for tenant, role in (
            (tenant_a, "writer"), (tenant_a, "owner"), (tenant_b, "writer"), (tenant_b, "owner"),
        )
    )
    legacy_identity = {"id": "legacy", "kind": "user", "role": "owner", "token": "only-legacy"}
    identities = json.dumps([seller, owner, foreign_seller, foreign_owner, legacy_identity])
    monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES", identities)
    registry = configured_identities(identities)
    core = Container(postgres_url)
    session, run = core.database_provider.session, core.unit_of_work.run
    run(lambda: create_tenant_schema(session))
    run(lambda: create_tenant_club_schema(session))
    context = TenantContext(tenant_a, UUID(owner["id"]))
    foreign_context = TenantContext(tenant_b, UUID(foreign_owner["id"]))
    gateway = ScopedOutcomeGateway(core, registry, context)
    foreign_gateway = ScopedOutcomeGateway(core, registry, foreign_context)
    admin, operator = owner["token"], seller["token"]
    store = gateway.resolve(admin)
    run(store.init)
    legacy = OutcomeIdentityGateway(core, registry, tenant_a).resolve("only-legacy")
    with pytest.raises(PermissionError, match="scope mode"):
        run(legacy.init)
    with pytest.raises(PermissionError, match="scope mode"):
        run(lambda: legacy.gate("owner"))
    with pytest.raises(PermissionError, match="organization"):
        run(foreign_gateway.resolve(foreign_owner["token"]).init)
    with pytest.raises(PermissionError):
        gateway.resolve(foreign_seller["token"])
    with pytest.raises(PermissionError):
        SyntheticImportStore(gateway.core, tenant_b)
    ledger = SyntheticImportStore(gateway.core, tenant_a)
    run(ledger.init)
    run(lambda: initialize_handoff(ledger))
    journey = SyntheticJourney(gateway, ledger)
    journey.initialize_delivery(admin)
    journey.workflow.initialize(admin)

    anchor = datetime.now(UTC)
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls.current if tz is None else cls.current.astimezone(tz)

    def as_clock(dt):
        return Clock.fromtimestamp(dt.timestamp(), UTC)

    Clock.current = anchor - timedelta(days=2)
    monkeypatch.setattr(outcome_store, "datetime", Clock)
    experiment, batch, workflow = uuid4(), uuid4(), uuid4()
    run(lambda: store.create(experiment, as_clock(anchor - timedelta(days=1)),
                             as_clock(anchor + timedelta(days=1)), "synthetic tenant journey"))
    with TestClient(create_app(core, enable_tenant_club=True)) as client:
        def enroll(actor, mobile, consent=True):
            return client.post(MEMBERS, headers=headers(actor), json={"mobile": mobile, "consent": consent, "policy_version": "sandbox-v1", "operation_id": str(uuid4())})

        assert enroll(seller, "09000001000", False).status_code == 422
        members, request_ids = [], []
        for i in range(4):
            response = enroll(seller, f"0900000100{i}")
            assert response.status_code == 200
            member = UUID(response.json()["member_id"])
            members.append(member)
            request_ids.append(UUID(response.headers["X-Request-ID"]))
            with pytest.raises(PermissionError, match="Scoped Outcome port"):
                run(lambda: store.register_synthetic_member(core, member, uuid4()))
            run(lambda: store.register_synthetic_member(gateway.core, member, uuid4()))
            run(lambda: store.consent(member, True))
            run(lambda: store.assign(experiment, member, "T" if i < 2 else "C"))
        foreign_member = UUID(enroll(foreign_seller, "09000001000").json()["member_id"])
        assert foreign_member != members[0]
        with pytest.raises(LookupError, match="Unknown fixture"):
            run(lambda: store.register_synthetic_member(gateway.core, foreign_member, uuid4()))
        assert client.post(f"{MEMBERS}/{members[0]}/activities",
                           headers=headers(foreign_seller, tenant_a),
                           json={"activity_id": str(uuid4()), "kind": "purchase"}).status_code == 404
        run(lambda: store.lock(experiment))
        Clock.current = anchor

        path = make_file(tmp_path, extension, anchor)
        rows, receipt = preview_file(path, "C")
        assert run(lambda: commit_file(ledger, batch, path, "C", receipt["approval_digest"]))
        mapping = {row["id"]: (members[i], uuid4())
                   for i, row in enumerate(row for row in rows if row["kind"] == "SALE")}
        def handoff():
            return integrate_synthetic_batch(gateway, admin, ledger, batch, experiment, mapping)

        with pytest.raises(ValueError, match="Undelivered"):
            handoff()

        original = ledger.consume
        def interrupted(event):
            original(event)
            raise RuntimeError("synthetic worker interruption")
        with monkeypatch.context() as fail:
            fail.setattr(ledger, "consume", interrupted)
            with pytest.raises(RuntimeError, match="interruption"):
                journey.deliver_import(admin, batch)
        assert run(ledger.counts) == (1, 3, 0)
        with pytest.raises(PermissionError):
            journey.deliver_import(foreign_owner["token"], batch)
        assert journey.deliver_import(admin, batch)
        assert not journey.deliver_import(admin, batch)
        assert run(ledger.counts) == (1, 3, 1)
        run(lambda: store.consent(members[0], False))
        with pytest.raises(PermissionError, match="scoped consent"):
            handoff()
        run(lambda: store.consent(members[0], True))
        assert handoff()["inserted"] == 2
        assert handoff()["replayed"] == 2
        activity = next(iter(mapping.values()))[1]
        assert run(lambda: store.verify_financial_trace(gateway.core, activity))
        with session.cursor() as cursor:
            cursor.execute("SELECT event_id FROM in05_activity WHERE tenant_id = %s AND activity_id = %s",
                           (tenant_a, activity))
            event_id = UUID(cursor.fetchone()["event_id"])
        assert foreign_gateway.core.outbox_repository.get_by_id(event_id) is None
        with pytest.raises(PermissionError, match="Delivered"):
            journey.create_purchase_workflow(operator, workflow, event_id)
        assert journey.deliver_purchase(admin, event_id)
        assert not journey.deliver_purchase(admin, event_id)
        assert journey.create_purchase_workflow(operator, workflow, event_id) == State.DRAFT
        assert journey.workflow.submit(operator, workflow) == State.AWAITING_APPROVAL
        with pytest.raises(PermissionError):
            journey.workflow.approve(operator, workflow)
        with pytest.raises(PermissionError):
            journey.workflow.approve(foreign_owner["token"], workflow)
        assert journey.workflow.approve(admin, workflow) == State.APPROVED
        assert journey.workflow.claim(admin, workflow) == State.RUNNING

        restarted_core = Container(postgres_url)
        restarted_gateway = ScopedOutcomeGateway(restarted_core, registry, context)
        restarted = SyntheticJourney(restarted_gateway, SyntheticImportStore(restarted_gateway.core, tenant_a))
        assert restarted.workflow.execute(admin, workflow) == State.SUCCEEDED
        assert restarted.workflow.execute(admin, workflow) == State.SUCCEEDED
        report_a = client.get(REPORT, params=REPORT_DATES, headers=headers(owner))
        report_b = client.get(REPORT, params=REPORT_DATES, headers=headers(foreign_owner, tenant_a))
        assert report_a.status_code == report_b.status_code == 200
        assert (report_a.json()["new_members"], report_a.json()["purchases"]) == (4, 2)
        assert (report_b.json()["new_members"], report_b.json()["purchases"]) == (1, 0)

    scoped_audit = PostgresTenantRepository(session, context)
    for request in request_ids:
        assert scoped_audit.get_audit(request) == {
            "actor_id": UUID(seller["id"]), "action": "member.enroll:allowed",
        }
        assert PostgresTenantRepository(session, foreign_context).get_audit(request) is None
    with session.cursor() as cursor:
        cursor.execute("SELECT tenant, source_ref FROM baios_sandbox_workflow_receipt")
        assert cursor.fetchall() == [{"tenant": tenant_a, "source_ref": event_id}]
        cursor.execute("SELECT state, actor FROM baios_sandbox_workflow_audit WHERE workflow = %s", (workflow,))
        assert {row["state"]: row["actor"] for row in cursor.fetchall()} == {
            **dict.fromkeys(["draft", "awaiting_approval"], UUID(seller["id"])),
            **dict.fromkeys(["approved", "running", "succeeded"], UUID(owner["id"])),
        }
        cursor.execute("SELECT DISTINCT tenant_id, actor_id FROM baios_synthetic_journey_delivery")
        assert cursor.fetchall() == [{"tenant_id": tenant_a, "actor_id": UUID(owner["id"])}]
        for table in ("baios_club_members", "baios_outbox"):
            cursor.execute(f"SELECT COUNT(*) AS n FROM {table}")
            assert cursor.fetchone()["n"] == 0
