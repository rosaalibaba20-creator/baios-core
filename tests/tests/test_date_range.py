from dataclasses import FrozenInstanceError
from datetime import date

import pytest

from domains.contracts.value_objects.date_range import DateRange as ContractDateRange
from shared.value_objects.date_range import DateRange


def test_date_ranges_compare_by_their_dates_and_are_immutable():
    start = date(2028, 2, 28)
    end = date(2028, 3, 1)
    period = DateRange(start, end)

    assert period == DateRange(start, end)
    assert period.duration_days == 2
    with pytest.raises(FrozenInstanceError):
        period.end_date = start


def test_same_day_date_range_is_valid():
    day = date(2028, 2, 29)
    assert DateRange(day, day).duration_days == 0


def test_date_range_rejects_end_before_start():
    with pytest.raises(ValueError, match="End date cannot be earlier than start date"):
        DateRange(date(2028, 3, 1), date(2028, 2, 29))


def test_contract_import_resolves_to_shared_date_range():
    assert ContractDateRange is DateRange
