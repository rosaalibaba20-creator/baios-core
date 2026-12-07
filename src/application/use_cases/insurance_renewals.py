from dataclasses import dataclass
from datetime import UTC, date, datetime
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from domains.insurance.policy import Policy, RENEWAL_WINDOW
from domains.insurance.renewal_follow_up_recorded import RenewalFollowUpRecorded
from infrastructure.outbox.outbox_message import OutboxMessage


_PILOT_TIME_ZONE = ZoneInfo("Asia/Tehran")


class PolicyConflict(ValueError):
    pass


class InvalidRenewalMetricsPeriod(ValueError):
    pass


@dataclass(frozen=True)
class RenewalMetrics:
    expired_count: int
    followed_up_on_time_count: int

    @property
    def followed_up_percentage(self) -> float | None:
        if self.expired_count == 0:
            return None
        return round(100 * self.followed_up_on_time_count / self.expired_count, 2)


class InsuranceRenewals:
    def __init__(self, repository, unit_of_work, outbox_repository):
        self.repository = repository
        self.unit_of_work = unit_of_work
        self.outbox_repository = outbox_repository

    def register(self, policy: Policy) -> Policy:
        def operation():
            if self.repository.insert_if_absent(policy):
                return policy
            stored = self.repository.get(policy.policy_id)
            if (stored.start_date, stored.end_date) != (policy.start_date, policy.end_date):
                raise PolicyConflict(policy.policy_id)
            return stored

        return self.unit_of_work.run(operation)

    def daily(self):
        today = datetime.now(_PILOT_TIME_ZONE).date()
        return today, self.repository.list_due(today, today + RENEWAL_WINDOW)

    def metrics(self, from_date: date, to_date: date) -> RenewalMetrics:
        today = datetime.now(_PILOT_TIME_ZONE).date()
        if from_date > to_date or to_date >= today:
            raise InvalidRenewalMetricsPeriod
        counts = self.repository.count_expired_follow_ups(from_date, to_date, _PILOT_TIME_ZONE)
        return RenewalMetrics(*counts)

    def confirm(self, policy_id: str, *, actor_id: str, request_id: UUID) -> Policy | None:
        def operation():
            policy = self.repository.get(policy_id, for_update=True)
            if policy is None:
                return None

            now = datetime.now(UTC)
            confirmed = policy.confirm(
                today=now.astimezone(_PILOT_TIME_ZONE).date(), at=now, actor_id=actor_id,
            )
            if confirmed is policy:
                return policy

            self.repository.save_follow_up(confirmed)
            event = RenewalFollowUpRecorded(
                policy_id,
                event_id=str(uuid4()),
                occurred_at=now,
                correlation_id=request_id,
            )
            self.outbox_repository.save(OutboxMessage.from_event(event, request_id=request_id))
            return confirmed

        return self.unit_of_work.run(operation)
