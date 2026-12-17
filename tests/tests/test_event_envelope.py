from datetime import UTC, date, datetime
from uuid import uuid4

import pytest

from application.commands.create_contract import CreateContractCommand
from application.use_cases import insurance_renewals
from bootstrap.container import Container
from domains.contracts.events.contract_created import ContractCreated
from domains.customer_club.events import ClubActivityRecorded, ClubMemberEnrolled
from domains.import_events import SyntheticImportRecorded
from domains.insurance.policy import Policy
from domains.insurance.renewal_follow_up_recorded import RenewalFollowUpRecorded
from infrastructure.outbox.outbox_message import OutboxMessage
from infrastructure.outbox.outbox_processor import OutboxProcessor, _EVENT_TYPES
from infrastructure.outbox.outbox_repository import InMemoryOutboxRepository
from infrastructure.outbox.postgres_outbox_repository import (
    PostgresDeadLetterRepository,
    PostgresOutboxEnvelopeStore,
    PostgresOutboxRepository,
    create_outbox_envelope_schema,
)
from shared.events.domain_event import DomainEvent


class _SpyDispatcher:
    def __init__(self):
        self.events = []

    def dispatch(self, event):
        self.events.append(event)


def test_all_builtin_events_support_adr056_envelope_while_preserving_legacy_payload():
    now = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)
    corr = uuid4()
    cause = str(uuid4())
    member_id = uuid4()
    activity_id = uuid4()
    tenant_id = uuid4()
    batch_id = uuid4()

    contract = ContractCreated("C-ENV-1", event_id="E-1", occurred_at=now, version=2, correlation_id=corr, causation_id=cause)
    assert contract.to_payload() == {"contract_id": "C-ENV-1"}
    assert contract.version == 2
    assert contract.correlation_id == str(corr)
    assert contract.causation_id == cause
    assert contract.to_envelope() == {
        "event_id": "E-1",
        "event_type": "ContractCreated",
        "version": 2,
        "occurred_at": now.isoformat(),
        "correlation_id": str(corr),
        "causation_id": cause,
        "payload": {"contract_id": "C-ENV-1"},
    }

    enrolled = ClubMemberEnrolled(member_id, event_id="E-2", occurred_at=now, correlation_id=corr)
    assert enrolled.to_payload() == {"member_id": str(member_id)}
    assert enrolled.version == 1

    activity = ClubActivityRecorded(
        member_id, activity_id, "purchase",
        event_id="E-3", occurred_at=now, **enrolled.causation_context(),
    )
    assert activity.to_payload() == {
        "member_id": str(member_id),
        "activity_id": str(activity_id),
        "kind": "purchase",
    }
    assert activity.correlation_id == str(corr)
    assert activity.causation_id == "E-2"

    renewal = RenewalFollowUpRecorded("P-1", event_id="E-4", occurred_at=now)
    assert renewal.to_payload() == {"policy_id": "P-1"}
    assert (renewal.version, renewal.correlation_id, renewal.causation_id) == (1, None, None)

    imported = SyntheticImportRecorded(
        tenant_id, batch_id, "sha256:abc",
        event_id="E-5", occurred_at=now, version=1, correlation_id=corr, causation_id="E-0",
    )
    assert imported.to_payload() == {
        "tenant": str(tenant_id),
        "batch": str(batch_id),
        "digest": "sha256:abc",
    }
    assert imported.correlation_id == str(corr)
    assert imported.causation_id == "E-0"


@pytest.mark.parametrize("bad_version", [0, -1, True, "1", 1.5, 2147483648])
def test_event_and_outbox_reject_invalid_versions(bad_version):
    with pytest.raises(ValueError):
        ContractCreated("C-BAD", event_id="E-BAD", version=bad_version)
    with pytest.raises(ValueError):
        OutboxMessage("M-BAD", "ContractCreated", {"contract_id": "C-BAD"}, version=bad_version)


@pytest.mark.parametrize("bad_trace", ["", "   ", "bad\x00trace"])
def test_event_and_outbox_reject_empty_or_nul_trace_ids(bad_trace):
    with pytest.raises(ValueError):
        ContractCreated("C-BAD", event_id="E-BAD", correlation_id=bad_trace)
    with pytest.raises(ValueError):
        OutboxMessage("M-BAD", "ContractCreated", {"contract_id": "C-BAD"}, causation_id=bad_trace)


def test_event_rejects_non_string_or_uuid_trace_ids():
    with pytest.raises(TypeError):
        ContractCreated("C-BAD", event_id="E-BAD", correlation_id=12345)


def test_outbox_message_resolves_request_id_fallback_and_preserves_explicit_envelope():
    req_id = uuid4()
    explicit_corr = str(uuid4())
    cause_id = str(uuid4())

    implicit_event = ContractCreated("C-1", event_id="M-1", occurred_at=datetime(2026, 12, 7, tzinfo=UTC))
    implicit_msg = OutboxMessage.from_event(implicit_event, request_id=req_id)
    assert implicit_msg.version == 1
    assert implicit_msg.correlation_id == str(req_id)
    assert implicit_msg.causation_id is None
    assert implicit_msg.to_envelope()["correlation_id"] == str(req_id)

    explicit_event = ContractCreated(
        "C-2",
        event_id="M-2",
        occurred_at=datetime(2026, 12, 7, tzinfo=UTC),
        version=3,
        correlation_id=explicit_corr,
        causation_id=cause_id,
    )
    explicit_msg = OutboxMessage.from_event(explicit_event, request_id=req_id)
    assert explicit_msg.version == 3
    assert explicit_msg.correlation_id == explicit_corr
    assert explicit_msg.causation_id == cause_id


def test_outbox_processor_propagates_envelope_and_supports_legacy_event_classes(monkeypatch):
    class LegacyCustomEvent(DomainEvent):
        event_type = "LegacyCustomEvent"

        def __init__(self, marker: str, *, event_id, occurred_at):
            super().__init__(event_id=event_id, occurred_at=occurred_at)
            self.marker = marker

        def to_payload(self) -> dict[str, object]:
            return {"marker": self.marker}

        @classmethod
        def from_payload(cls, payload, *, event_id, occurred_at):
            return cls(payload["marker"], event_id=event_id, occurred_at=occurred_at)

    monkeypatch.setitem(_EVENT_TYPES, LegacyCustomEvent.event_type, LegacyCustomEvent)

    repository = InMemoryOutboxRepository()
    dispatcher = _SpyDispatcher()
    processor = OutboxProcessor(repository, dispatcher)

    modern_msg = OutboxMessage(
        "M-MOD",
        "ContractCreated",
        {"contract_id": "C-MOD"},
        version=2,
        correlation_id="corr-123",
        causation_id="cause-456",
    )
    legacy_cls_msg = OutboxMessage(
        "M-LEG-CLS",
        "LegacyCustomEvent",
        {"marker": "ok"},
        version=2,
        correlation_id="corr-leg",
        causation_id="cause-leg",
    )

    class _LegacyMessageWithoutEnvelopeAttrs:
        message_id = "M-OLD-MSG"
        event_type = "ContractCreated"
        payload = {"contract_id": "C-OLD"}
        created_at = datetime(2026, 12, 7, tzinfo=UTC)
        processed = False
        processed_at = None
        dead_letter = False
        attempt_count = 0
        max_attempts = 3
        last_error = None

        def can_retry(self):
            return not self.processed

        def record_attempt(self):
            self.attempt_count += 1

        def mark_as_processed(self):
            self.processed = True

        def is_processed(self):
            return self.processed

        def is_dead_letter(self):
            return self.dead_letter

    repository.save(modern_msg)
    repository.save(legacy_cls_msg)
    repository.save(_LegacyMessageWithoutEnvelopeAttrs())

    assert processor.process_pending() == 3
    dispatched_mod, dispatched_leg_cls, dispatched_old_msg = dispatcher.events

    assert (dispatched_mod.version, dispatched_mod.correlation_id, dispatched_mod.causation_id) == (
        2, "corr-123", "cause-456"
    )
    assert (dispatched_leg_cls.version, dispatched_leg_cls.correlation_id, dispatched_leg_cls.causation_id) == (
        2, "corr-leg", "cause-leg"
    )
    assert dispatched_leg_cls.marker == "ok"
    assert (dispatched_old_msg.version, dispatched_old_msg.correlation_id, dispatched_old_msg.causation_id) == (
        1, None, None
    )


def test_in_memory_use_cases_propagate_correlation_id_to_event_bus(monkeypatch):
    # This envelope test uses a fixed renewal date; freeze the pilot clock
    # rather than changing the domain eligibility rule as wall time advances.
    fixed_now = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)

    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed_now.astimezone(tz)

    monkeypatch.setattr(insurance_renewals, "datetime", FixedDateTime)
    container = Container()
    contract_events = []
    club_enrolled = []
    club_activities = []
    renewals = []
    container.bus.subscribe(ContractCreated, contract_events.append)
    container.bus.subscribe(ClubMemberEnrolled, club_enrolled.append)
    container.bus.subscribe(ClubActivityRecorded, club_activities.append)
    container.bus.subscribe(RenewalFollowUpRecorded, renewals.append)

    req_contract = uuid4()
    container.create_contract_handler.handle(
        CreateContractCommand(
            contract_id="C-CORR",
            customer_id="CU-1",
            title="Contract Envelope",
            start_date="2026-12-01",
            end_date="2027-12-01",
            request_id=req_contract,
        )
    )
    assert len(contract_events) == 1
    assert contract_events[0].version == 1
    assert contract_events[0].correlation_id == str(req_contract)

    req_enroll = uuid4()
    member = container.customer_club.enroll("09000000077", "Test", consent=True, request_id=req_enroll)
    req_activity = uuid4()
    container.customer_club.record_activity(member.member_id, uuid4(), "visit", request_id=req_activity)

    policy = Policy("P-ENV", date(2026, 1, 1), date(2026, 12, 10))
    container.insurance_renewals.register(policy)
    req_renewal = uuid4()
    container.insurance_renewals.confirm("P-ENV", actor_id="owner-1", request_id=req_renewal)

    assert container.outbox_processor.process_pending() == 3
    assert len(club_enrolled) == 1
    assert club_enrolled[0].correlation_id == str(req_enroll)
    assert len(club_activities) == 1
    assert club_activities[0].correlation_id == str(req_activity)
    assert len(renewals) == 1
    assert renewals[0].correlation_id == str(req_renewal)
    assert renewals[0].occurred_at == fixed_now


@pytest.mark.postgres
def test_postgres_legacy_outbox_defaults_and_opt_in_envelope_sidecar_roundtrip(postgres_url, monkeypatch):
    monkeypatch.setenv("BAIOS_DATABASE_URL", postgres_url)
    writer = Container(postgres_url)

    # 1. Legacy baios_outbox without sidecar table preserves schema [1..8] and derives correlation_id from request_id.
    legacy_req = uuid4()
    writer.create_contract_handler.handle(
        CreateContractCommand(
            contract_id="C-PG-LEGACY-ENV",
            customer_id="CU-PG",
            title="Legacy Outbox Row",
            start_date="2026-12-01",
            end_date="2027-12-01",
            request_id=legacy_req,
        )
    )
    legacy_msg, = writer.outbox_repository.get_unprocessed()
    assert legacy_msg.version == 1
    assert legacy_msg.correlation_id == str(legacy_req)
    assert legacy_msg.causation_id is None
    assert legacy_msg.payload == {"contract_id": "C-PG-LEGACY-ENV"}

    # 2. Opt-in baios_outbox_envelopes sidecar persists explicit version, correlation_id, causation_id across restarts & DLQ requeue.
    session = writer.database_provider.session
    writer.unit_of_work.run(lambda: create_outbox_envelope_schema(session))
    envelope_store = PostgresOutboxEnvelopeStore(session)
    env_repo = PostgresOutboxRepository(session, envelope_store=envelope_store)

    # Legacy row written before sidecar creation still hydrates cleanly with defaults.
    hydrated_legacy = env_repo.get_by_id(legacy_msg.message_id)
    assert hydrated_legacy.version == 1
    assert hydrated_legacy.correlation_id == str(legacy_req)
    assert hydrated_legacy.causation_id is None

    explicit_msg = OutboxMessage(
        str(uuid4()),
        ContractCreated.event_type,
        {"contract_id": "C-PG-ENVELOPE"},
        max_attempts=1,
        request_id=uuid4(),
        version=2,
        correlation_id="corr-pg-root",
        causation_id=legacy_msg.message_id,
    )
    writer.unit_of_work.run(lambda: env_repo.save(explicit_msg))

    restarted = Container(postgres_url)
    restarted_store = PostgresOutboxEnvelopeStore(restarted.database_provider.session)
    restarted_repo = PostgresOutboxRepository(restarted.database_provider.session, envelope_store=restarted_store)
    restarted_dlq = PostgresDeadLetterRepository(restarted_repo)
    restarted_processor = OutboxProcessor(
        restarted_repo,
        restarted.dispatcher,
        unit_of_work=restarted.unit_of_work,
    )

    fail_once = {"fail": True}
    delivered = []

    def handler(event):
        if event.contract_id == "C-PG-ENVELOPE" and fail_once["fail"]:
            fail_once["fail"] = False
            raise RuntimeError("transient handler failure")
        delivered.append(event)

    restarted.bus.subscribe(ContractCreated, handler)
    assert restarted_processor.process_pending() == 1  # legacy succeeds, explicit goes to DLQ
    dlq_item, = restarted_dlq.get_all()
    assert dlq_item.message_id == explicit_msg.message_id
    assert (dlq_item.version, dlq_item.correlation_id, dlq_item.causation_id) == (
        2, "corr-pg-root", legacy_msg.message_id
    )

    assert restarted_repo.requeue_dead_letter(explicit_msg.message_id) is True
    assert restarted_processor.process_pending() == 1
    replayed_explicit = next(e for e in delivered if e.contract_id == "C-PG-ENVELOPE")
    assert replayed_explicit.version == 2
    assert replayed_explicit.correlation_id == "corr-pg-root"
    assert replayed_explicit.causation_id == legacy_msg.message_id

    # Core migrations include the budget ledger at Migration 10 (1..10).
    with restarted.database_provider.session.cursor() as cursor:
        cursor.execute("SELECT version FROM baios_schema_migrations ORDER BY version")
        assert [row["version"] for row in cursor] == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
