from datetime import date, datetime

import pytest

from domains.contracts.entities.contract import Contract, ContractValidationError


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("title", "", "title"),
        ("title", " \t\n", "title"),
        ("start_date", "2026-02-29", "start_date"),
        ("start_date", "20261101", "start_date"),
        ("end_date", datetime(2027, 11, 1), "end_date"),
        ("end_date", None, "end_date"),
        ("end_date", "2026-10-31", "End date"),
    ],
)
def test_new_contract_rejects_invalid_details(field, value, message):
    details = dict(
        title="Business Insurance",
        start_date="2026-11-01",
        end_date="2027-11-01",
        customer="CU-VALIDATION",
    )
    details[field] = value

    with pytest.raises(ContractValidationError, match=message):
        Contract(**details)


def test_contract_accepts_a_same_day_range_and_preserves_valid_values():
    start = date(2028, 2, 29)

    contract = Contract("  Business Insurance  ", start, "2028-02-29", "CU-VALIDATION")

    assert contract.title == "  Business Insurance  "
    assert contract.start_date == start
    assert contract.end_date == "2028-02-29"
