"""Deterministic consent boundary tests; no real customer records."""
from unittest.mock import Mock
from uuid import uuid4

import pytest

from application.use_cases.customer_club import CustomerClub, MembershipConsentRequired


@pytest.mark.parametrize("consent", [False, None, 0, 1, "true", "false", [], {}])
def test_non_true_consent_rejected_before_any_dependency_call(consent):
    repository, uow, outbox = Mock(), Mock(), Mock()
    club = CustomerClub(repository, uow, outbox)
    with pytest.raises(MembershipConsentRequired):
        club.enroll("09000000001", None, consent=consent, request_id=uuid4())
    assert repository.mock_calls == []
    assert uow.mock_calls == []
    assert outbox.mock_calls == []


def test_true_consent_enters_transaction_and_records_correlated_event():
    repository, uow, outbox = Mock(), Mock(), Mock()
    repository.insert_member.side_effect = lambda member: member
    uow.run.side_effect = lambda operation: operation()
    club = CustomerClub(repository, uow, outbox)
    request_id = uuid4()
    member = club.enroll("09000000001", None, consent=True, request_id=request_id)
    assert member.mobile == "+989000000001"
    uow.run.assert_called_once()
    repository.insert_member.assert_called_once_with(member)
    outbox.save.assert_called_once()
    event = outbox.save.call_args.args[0]
    assert event.event_type == "ClubMemberEnrolled"
    assert event.request_id == request_id
    assert event.payload == {"member_id": str(member.member_id)}
