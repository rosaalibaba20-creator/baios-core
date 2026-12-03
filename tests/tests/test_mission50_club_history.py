from unittest.mock import Mock
from uuid import uuid4
import pytest
from application.use_cases.customer_club import CustomerClub


@pytest.mark.parametrize('limit,offset', [(0,0),(101,0),(True,0),(1.5,0),(1,-1),(1,2147483648),(1,False),(1,'0')])
def test_invalid_history_bounds(limit,offset):
    repo=Mock()
    club=CustomerClub(repo,Mock(),Mock())
    with pytest.raises(ValueError,match='Invalid history'):
        club.history(uuid4(),limit=limit,offset=offset)
    assert repo.mock_calls == []


@pytest.mark.parametrize('limit,offset', [(1,0),(100,2147483647)])
def test_valid_history_bounds(limit,offset):
    repo=Mock()
    repo.member_exists.return_value=True
    repo.list_activities.return_value=[]
    member=uuid4()
    assert CustomerClub(repo,Mock(),Mock()).history(member,limit=limit,offset=offset)==[]
    repo.list_activities.assert_called_once_with(member,limit=limit,offset=offset)
