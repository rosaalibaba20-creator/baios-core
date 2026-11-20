from datetime import date

import pytest

from application.use_cases.recommend_contract_follow_up import recommend_contract_follow_up
from domains.contracts.entities.contract import Contract


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        ("2026-11-21", "2026-12-21", "prepare_start"),
        ("2026-11-01", "2026-11-19", "review_expiry"),
        ("2026-11-01", "2026-11-20", "review_renewal"),
        ("2026-11-20", date(2026, 12, 20), "review_renewal"),
        ("2026-11-20", "2026-12-21", "monitor"),
        ("2026-12-01", "2026-11-30", "check_dates"),
        ("2026-11-01", "invalid", "check_dates"),
        ("20261101", "2026-12-01", "check_dates"),
    ],
)
def test_recommend_contract_follow_up(start, end, expected):
    contract = Contract.from_storage(
        contract_id="synthetic-contract",
        title="Synthetic contract",
        start_date=start,
        end_date=end,
        customer="synthetic-customer",
        created_at=None,
        updated_at=None,
    )
    assert recommend_contract_follow_up(contract, as_of=date(2026, 11, 20)) == expected
