from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta

from shared.value_objects.date_range import DateRange


RENEWAL_WINDOW = timedelta(days=30)


class RenewalNotEligible(ValueError):
    pass


@dataclass(frozen=True)
class Policy:
    policy_id: str
    start_date: date
    end_date: date
    followed_up_at: datetime | None = None
    followed_up_by: str | None = None

    def __post_init__(self) -> None:
        DateRange(self.start_date, self.end_date)

    def is_due(self, today: date) -> bool:
        return self.start_date <= today <= self.end_date <= today + RENEWAL_WINDOW

    def confirm(self, *, today: date, at: datetime, actor_id: str) -> "Policy":
        if self.followed_up_at is not None:
            return self
        if not self.is_due(today):
            raise RenewalNotEligible(self.policy_id)
        return replace(self, followed_up_at=at, followed_up_by=actor_id)
