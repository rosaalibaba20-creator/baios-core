from datetime import date

import pytest

from application.use_cases.recommend_contract_follow_up import (
    FollowUpDecision,
    assess_contract_follow_up,
    recommend_contract_follow_up,
)
from domains.contracts.entities.contract import Contract


@pytest.mark.parametrize(
    ("start", "end", "recommendation", "reason", "days_until_end"),
    [
        ("2026-11-21", "2026-12-21", "prepare_start", "start_in_future", 31),
        ("2026-11-21", "2026-11-22", "prepare_start", "start_in_future", 2),
        ("2026-11-01", "2026-11-19", "review_expiry", "end_in_past", -1),
        ("2026-11-01", "2026-11-20", "review_renewal", "within_renewal_window", 0),
        ("2026-11-20", "2026-11-20", "review_renewal", "within_renewal_window", 0),
        ("2026-11-20", "2026-12-19", "review_renewal", "within_renewal_window", 29),
        ("2026-11-20", date(2026, 12, 20), "review_renewal", "within_renewal_window", 30),
        ("2026-11-20", "2026-12-21", "monitor", "outside_renewal_window", 31),
        ("2026-12-01", "2026-11-30", "check_dates", "reversed_date_range", None),
        ("2026-11-01", "invalid", "check_dates", "invalid_date", None),
        ("20261101", "2026-12-01", "check_dates", "invalid_date", None),
    ],
)
def test_recommend_contract_follow_up(start, end, recommendation, reason, days_until_end):
    contract = Contract.from_storage(
        contract_id="synthetic-contract",
        title="Synthetic contract",
        start_date=start,
        end_date=end,
        customer="synthetic-customer",
        created_at=None,
        updated_at=None,
    )
    as_of = date(2026, 11, 20)
    assert assess_contract_follow_up(contract, as_of=as_of) == FollowUpDecision(
        recommendation, reason, days_until_end
    )
    assert recommend_contract_follow_up(contract, as_of=as_of) == recommendation
