from dataclasses import dataclass
import inspect
from itertools import islice
from threading import RLock

from domains.contracts.events.contract_created import ContractCreated
from domains.import_events import SyntheticImportRecorded
from domains.customer_club.events import ClubActivityRecorded, ClubMemberEnrolled
from domains.insurance.renewal_follow_up_recorded import RenewalFollowUpRecorded
from domains.memory.events import BusinessMemoryConsentRevoked, BusinessMemoryRecorded
from domains.missions.events import (
    MissionApprovalRequested,
    MissionApproved,
    MissionCancelled,
    MissionCompleted,
    MissionEnqueued,
    MissionStarted,
)
from shared.events.domain_event import DomainEvent


_EVENT_TYPES = {
    event.event_type: event for event in (
        ContractCreated,
        RenewalFollowUpRecorded,
        ClubMemberEnrolled,
        ClubActivityRecorded,
        SyntheticImportRecorded,
        BusinessMemoryRecorded,
        BusinessMemoryConsentRevoked,
        MissionEnqueued,
        MissionApprovalRequested,
        MissionApproved,
        MissionStarted,
        MissionCompleted,
        MissionCancelled,
    )
}


class _DispatchFailed(Exception):
    """Signal that dispatch must be rolled back before saving the retry state."""


@dataclass(frozen=True)
class BatchResult:
    selected: int
    delivered: int

    @property
    def not_delivered(self) -> int:
        return self.selected - self.delivered


class OutboxProcessor:
    def __init__(
        self, repository, dispatcher, dead_letter_repository=None, *, unit_of_work=None
    ):
        self.repository = repository
        self.dispatcher = dispatcher
        self.dead_letter_repository = dead_letter_repository
        self.unit_of_work = unit_of_work
        self._lock = RLock()

    def process_pending(self, *, limit: int | None = None):
        return self.process_batch(limit=limit).delivered

    def process_batch(self, *, limit: int | None = None) -> BatchResult:
        if limit is not None and (type(limit) is not int or limit <= 0):
            raise ValueError("Outbox batch size must be positive")
        if self.unit_of_work is None:
            eligible = (message for message in self.repository.get_unprocessed()
                        if message.can_retry())
            messages = islice(eligible, limit)
            message_ids = (message.message_id for message in messages)
        else:
            message_ids = self.repository.get_pending_ids(limit=limit)

        selected = delivered = 0
        for message_id in message_ids:
            selected += 1
            delivered += self.process_message(message_id)
        return BatchResult(selected=selected, delivered=delivered)

    def process_message(self, message_id):
        if self.unit_of_work is None:
            with self._lock:
                return self._process(self.repository.get_by_id(message_id))

        with self.repository.processing_lock(message_id) as acquired:
            if not acquired:
                return False

            try:
                return self.unit_of_work.run(
                    lambda: self._process(self.repository.get_for_processing(message_id))
                )
            except _DispatchFailed as failure:
                cause = failure.__cause__
                # The failed unit of work has already rolled back and closed its connection.
                try:
                    self.unit_of_work.run(
                        lambda: self._record_failed_attempt(message_id, cause)
                    )
                except Exception as error:
                    error.add_note(f"Could not save retry state for outbox message {message_id}")
                    raise
                return False

    def _process(self, message):
        if message is None or not message.can_retry():
            return False

        message.record_attempt()
        try:
            event = self._build_event(message)
            self.dispatcher.dispatch(event)
        except Exception as error:
            if self.unit_of_work is not None:
                raise _DispatchFailed from error
            message.record_failure(error)
        else:
            message.mark_as_processed()

        self._save_message(message)
        return message.is_processed()

    def _record_failed_attempt(self, message_id, error):
        message = self.repository.get_for_processing(message_id)
        if message is None:
            raise RuntimeError("Outbox message is no longer available for retry")

        message.record_attempt()
        message.record_failure(error)
        self._save_message(message)

    def _save_message(self, message):
        self.repository.save(message)
        if message.is_dead_letter() and self.dead_letter_repository is not None:
            self.dead_letter_repository.save(message)

    def _build_event(self, message):
        event_type = _EVENT_TYPES.get(message.event_type)
        if event_type is None:
            raise ValueError(f"Unknown event type: {message.event_type}")
        version = getattr(message, "version", 1)
        correlation_id = getattr(message, "correlation_id", None)
        causation_id = getattr(message, "causation_id", None)
        envelope_kwargs = {
            "version": version,
            "correlation_id": correlation_id,
            "causation_id": causation_id,
        }
        parameters = inspect.signature(event_type.from_payload).parameters
        accepts_var_kw = any(
            param.kind == inspect.Parameter.VAR_KEYWORD for param in parameters.values()
        )
        supported = (
            envelope_kwargs
            if accepts_var_kw
            else {k: v for k, v in envelope_kwargs.items() if k in parameters}
        )
        event = event_type.from_payload(
            message.payload,
            event_id=message.message_id,
            occurred_at=message.created_at,
            **supported,
        )
        if isinstance(event, DomainEvent) and len(supported) < len(envelope_kwargs):
            event.apply_envelope(**envelope_kwargs)
        return event
