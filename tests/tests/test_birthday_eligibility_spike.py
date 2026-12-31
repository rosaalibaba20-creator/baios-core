from datetime import datetime, timezone
import pytest
from domains.birthday_economy.eligibility import BirthdayPreference, is_birthday_candidate


def candidate(pref, now, consent=True, adult=True):
    return is_birthday_candidate(pref, now=now, network_opt_in=consent, adult_eligible=adult)


def utc(y, m, d, h=12, minute=0):
    return datetime(y, m, d, h, minute, tzinfo=timezone.utc)


def test_match_and_nonmatch():
    pref = BirthdayPreference("gregorian", 12, 4)
    assert candidate(pref, utc(2026, 12, 4))
    assert not candidate(pref, utc(2026, 12, 5))


def test_tehran_midnight_boundary():
    pref = BirthdayPreference("gregorian", 12, 4)
    assert not candidate(pref, utc(2026, 12, 3, 20, 29))
    assert candidate(pref, utc(2026, 12, 3, 20, 30))


def test_leap_day_not_shifted():
    pref = BirthdayPreference("gregorian", 2, 29)
    assert candidate(pref, utc(2028, 2, 29))
    assert not candidate(pref, utc(2027, 2, 28))
    assert not candidate(pref, utc(2027, 3, 1))


@pytest.mark.parametrize("consent,adult", [(False, True), (True, False), (None, True),
                                            (1, True), ("true", True), (True, 1)])
def test_missing_or_nonliteral_authorization_denied(consent, adult):
    assert not candidate(BirthdayPreference("gregorian", 12, 4), utc(2026, 12, 4), consent, adult)


def test_solar_hijri_fails_closed_until_conversion_review():
    assert not candidate(BirthdayPreference("solar_hijri", 9, 13), utc(2026, 12, 4))


@pytest.mark.parametrize("calendar,month,day", [
    ("unknown", 1, 1), ("gregorian", 2, 30), ("gregorian", 13, 1),
    ("gregorian", 1, 0), ("gregorian", True, 1), ("gregorian", 1, "2"),
    ("solar_hijri", 7, 31), ("solar_hijri", 0, 1), ("solar_hijri", 12, 31),
])
def test_invalid_preference(calendar, month, day):
    with pytest.raises(ValueError):
        BirthdayPreference(calendar, month, day)


def test_naive_timestamp_rejected():
    with pytest.raises(ValueError):
        candidate(BirthdayPreference("gregorian", 1, 1), datetime(2026, 1, 1))


def test_preference_type_rejected():
    with pytest.raises(TypeError):
        candidate({"month": 1, "day": 1}, utc(2026, 1, 1))
