"""IN-33 synthetic eligibility spike; not connected to any runtime or data source.

The caller-provided flags are simulated facts, not authenticated consent or age
evidence. Solar Hijri conversion is deliberately disabled pending reviewed
calendar policy. Do not use this module to authorize delivery.
"""
from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

_TEHRAN = ZoneInfo("Asia/Tehran")


@dataclass(frozen=True, slots=True)
class BirthdayPreference:
    calendar: str
    month: int
    day: int

    def __post_init__(self):
        if type(self.calendar) is not str or self.calendar not in ("gregorian", "solar_hijri"):
            raise ValueError("Invalid calendar")
        if type(self.month) is not int or type(self.day) is not int:
            raise ValueError("Invalid birthday components")
        if self.calendar == "gregorian":
            # Leap reference year allows a valid February 29 preference.
            date(2000, self.month, self.day)
        else:
            if not 1 <= self.month <= 12:
                raise ValueError("Invalid month")
            limit = 31 if self.month <= 6 else 30
            if not 1 <= self.day <= limit:
                raise ValueError("Invalid day")


def is_birthday_candidate(preference: BirthdayPreference, *, now: datetime,
                          network_opt_in: bool, adult_eligible: bool) -> bool:
    """Pure synthetic match on Tehran local date; no event, state, or delivery.

    A missing anniversary (Feb 29 in a non-leap year) is not shifted.
    """
    if type(preference) is not BirthdayPreference:
        raise TypeError("BirthdayPreference required")
    if type(now) is not datetime or now.utcoffset() is None:
        raise ValueError("Aware datetime required")
    if network_opt_in is not True or adult_eligible is not True:
        return False
    if preference.calendar != "gregorian":
        return False
    today = now.astimezone(_TEHRAN).date()
    return (today.month, today.day) == (preference.month, preference.day)
