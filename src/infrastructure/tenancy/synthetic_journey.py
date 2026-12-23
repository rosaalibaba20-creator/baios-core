"""Sandbox-only, fixed delivery routes from the tenant club to IN-05/08 and Workflow."""

from uuid import NAMESPACE_URL, UUID, uuid5

from application.use_cases.customer_club import CustomerClub
from domains.customer_club.events import ClubActivityRecorded, ClubMemberEnrolled
from domains.import_events import SyntheticImportRecorded
from infrastructure.outbox.outbox_message import OutboxMessage
from infrastructure.outcome_identity_gateway import OutcomeIdentityGateway
from infrastructure.outcome_projection import OutcomeProjection
from infrastructure.outcome_store import GovernedOutcomeStore
from infrastructure.sandbox_workflow import SandboxWorkflow
from infrastructure.tenancy.customer_club import PostgresTenantClubRepository, TenantClubOutbox
from presentation.sandbox_identity import authenticate_token
from shared.tenant_context import TenantContext
from shared.tenant_resource_scope import TenantResourceKey


class _ScopedJourneyOutbox(TenantClubOutbox):
    def __init__(self, repository):
        super().__init__(repository.scope, repository.tenant_id)
        self.session = repository.session

    def save(self, message):
        if message.event_type in (ClubActivityRecorded.event_type, ClubMemberEnrolled.event_type):
            return super().save(message)
        if message.event_type != SyntheticImportRecorded.event_type:
            raise ValueError("Unsupported synthetic event")
        if UUID(message.payload["tenant"]) != self.tenant_id:
            raise PermissionError("Synthetic event scope mismatch")
        key = TenantResourceKey(self.tenant_id, UUID(message.payload["batch"]))
        self.scope.insert_resource(key, {"kind": "synthetic_import_batch"})
        self.scope.add_event_envelope(
            key, UUID(message.message_id), message.event_type, message.request_id,
            message.payload, message.created_at,
        )

    def get_by_id(self, message_id):
        with self.session.cursor() as cursor:
            cursor.execute("""
                SELECT message_id, event_type, payload, request_id, created_at
                FROM baios_tenant_outbox WHERE tenant_id = %s AND message_id = %s
            """, (self.tenant_id, UUID(str(message_id))))
            row = cursor.fetchone()
        return OutboxMessage(
            str(row["message_id"]), row["event_type"], row["payload"],
            created_at=row["created_at"], request_id=row["request_id"],
            correlation_id=row["request_id"],
        ) if row else None

    def trace_request(self, request_id, *, limit: int = 100):
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("Trace limit must be an integer between 1 and 1000")
        with self.session.cursor() as cursor:
            cursor.execute("""
                SELECT message_id::text AS message_id FROM baios_tenant_outbox
                WHERE tenant_id = %s AND request_id = %s ORDER BY created_at, message_id
                LIMIT %s
            """, (self.tenant_id, request_id, limit))
            return cursor.fetchall()


class _ScopedCorePort:
    def __init__(self, core, context):
        self.outcome_scope = context
        self.database_provider = core.database_provider
        self.unit_of_work = core.unit_of_work
        repository = PostgresTenantClubRepository(core.database_provider.session, context)
        self.outbox_repository = _ScopedJourneyOutbox(repository)
        self.customer_club = CustomerClub(repository, self.unit_of_work, self.outbox_repository)


class ScopedOutcomeGateway(OutcomeIdentityGateway):
    """Offline synthetic adapter, not registered on the legacy HTTP API."""

    def __init__(self, core, identities, context):
        if not isinstance(context, TenantContext) or not any(
            identity.tenant_context == context and (identity.actor_kind, identity.role) == ("user", "owner")
            for identity in identities.values()
        ):
            raise PermissionError("Configured Sandbox owner scope required")
        super().__init__(core, identities, context.tenant_id)
        self.core = _ScopedCorePort(core, context)

    def resolve(self, token):
        identity = authenticate_token(token, self.identities)
        if not identity or identity.tenant_context is None:
            raise PermissionError("Scoped authentication required")
        identity.tenant_context.require_tenant(self.tenant)
        roles = {("user", "owner"): "owner", ("user", "writer"): "seller", ("user", "reader"): "reviewer"}
        role = roles.get((identity.actor_kind, identity.role))
        if role is None:
            raise PermissionError("Denied")
        store = GovernedOutcomeStore(
            OutcomeProjection(self.core.database_provider.session, self.tenant),
            identity.tenant_context.actor_id, role,
        )
        store._outcome_scope = self.core.outcome_scope
        return store


class SyntheticJourney:
    """Deliver only known scoped events; acknowledge with the consumer in one transaction."""

    def __init__(self, gateway, ledger):
        if not isinstance(gateway, ScopedOutcomeGateway) or ledger.core is not gateway.core:
            raise PermissionError("Scoped Sandbox ledger required")
        self.gateway, self.ledger = gateway, ledger
        self.workflow = SandboxWorkflow(gateway)

    def initialize_delivery(self, token):
        store = self.gateway.resolve(token)

        def initialize():
            store.gate("owner")
            with store.s.cursor() as cursor:
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS baios_synthetic_journey_delivery (
                        tenant_id uuid NOT NULL, message_id uuid NOT NULL, actor_id uuid NOT NULL,
                        delivered_at timestamptz NOT NULL DEFAULT clock_timestamp(),
                        PRIMARY KEY (tenant_id, message_id),
                        FOREIGN KEY (tenant_id, message_id) REFERENCES baios_tenant_outbox (tenant_id, message_id)
                    )
                """)
        self.gateway.core.unit_of_work.run(initialize)

    def _deliver(self, token, message_id, event_type, consumer):
        store = self.gateway.resolve(token)
        message_id = UUID(str(message_id))

        def deliver():
            store.gate("owner")
            with store.s.cursor() as cursor:
                cursor.execute("""
                    SELECT event_type FROM baios_tenant_outbox
                    WHERE tenant_id = %s AND message_id = %s FOR UPDATE
                """, (store.tenant, message_id))
                row = cursor.fetchone()
                if row is None or row["event_type"] != event_type:
                    raise LookupError("Synthetic event not found")
                cursor.execute("""
                    SELECT 1 FROM baios_synthetic_journey_delivery WHERE tenant_id = %s AND message_id = %s
                """, (store.tenant, message_id))
                if cursor.fetchone():
                    return False
                message = self.gateway.core.outbox_repository.get_by_id(message_id)
                consumer(store, message)
                cursor.execute("""
                    INSERT INTO baios_synthetic_journey_delivery (tenant_id, message_id, actor_id)
                    VALUES (%s, %s, %s)
                """, (store.tenant, message_id, store.actor))
                return True
        return self.gateway.core.unit_of_work.run(deliver)

    def deliver_import(self, token, batch):
        batch = UUID(str(batch))
        message_id = uuid5(NAMESPACE_URL, f"in08:{self.gateway.tenant}:{batch}")

        def consume(store, message):
            event = SyntheticImportRecorded.from_payload(
                message.payload, event_id=message.message_id, occurred_at=message.created_at,
            )
            if event.batch != batch:
                raise ValueError("Conflicting import event")
            self.ledger.consume(event)

        return self._deliver(token, message_id, SyntheticImportRecorded.event_type, consume)

    def deliver_purchase(self, token, event_id):
        def consume(store, message):
            event = ClubActivityRecorded.from_payload(
                message.payload, event_id=message.message_id, occurred_at=message.created_at,
            )
            if not store.verify_financial_trace(self.gateway.core, event.activity_id):
                raise ValueError("Unverified financial activity")
            with store.s.cursor() as cursor:
                cursor.execute("""
                    SELECT event_id FROM in05_activity WHERE tenant_id = %s AND activity_id = %s
                """, (store.tenant, event.activity_id))
                if cursor.fetchone()["event_id"] != event.event_id:
                    raise ValueError("Conflicting purchase event")
            store.p.consume(event)  # Checks the replay equals the committed projection.

        return self._deliver(token, event_id, ClubActivityRecorded.event_type, consume)

    def create_purchase_workflow(self, token, workflow, event_id):
        store = self.gateway.resolve(token)
        event_id = UUID(str(event_id))

        def require_delivery():
            store.gate("owner", "seller")
            with store.s.cursor() as cursor:
                cursor.execute("""
                    SELECT 1 FROM baios_synthetic_journey_delivery AS receipt
                    JOIN baios_tenant_outbox AS event USING (tenant_id, message_id)
                    WHERE receipt.tenant_id = %s AND receipt.message_id = %s AND event.event_type = %s
                """, (store.tenant, event_id, ClubActivityRecorded.event_type))
                if not cursor.fetchone():
                    raise PermissionError("Delivered financial activity required")

        # Sandbox delivery receipts are append-only. No revoke/delete path.
        self.gateway.core.unit_of_work.run(require_delivery)
        return self.workflow.create(token, workflow, event_id)
