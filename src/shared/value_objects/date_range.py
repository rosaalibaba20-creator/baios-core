from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class DateRange:
    """An ordered pair of calendar dates that can start and end on the same day."""

    start_date: date
    end_date: date

    def __post_init__(self) -> None:
        if self.end_date < self.start_date:
            raise ValueError("End date cannot be earlier than start date.")

    @property
    def duration_days(self) -> int:
        return (self.end_date - self.start_date).days
