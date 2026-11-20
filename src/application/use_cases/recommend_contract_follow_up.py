from datetime import date
from typing import Literal

from domains.contracts.entities.contract import Contract


FollowUp = Literal["check_dates", "prepare_start", "review_renewal", "review_expiry", "monitor"]


def recommend_contract_follow_up(contract: Contract, *, as_of: date) -> FollowUp:
    """Suggest a follow-up from the stored dates without taking any action."""
    start_value, end_value = str(contract.start_date), str(contract.end_date)
    try:
        start, end = date.fromisoformat(start_value), date.fromisoformat(end_value)
    except ValueError:
        return "check_dates"

    if start.isoformat() != start_value or end.isoformat() != end_value or end < start:
        return "check_dates"
    if as_of < start:
        return "prepare_start"
    if as_of > end:
        return "review_expiry"
    if (end - as_of).days <= 30:
        return "review_renewal"
    return "monitor"
