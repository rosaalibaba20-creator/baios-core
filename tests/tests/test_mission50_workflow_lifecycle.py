from itertools import product
import pytest
from domains.workflow_lifecycle import WorkflowState as S, transition


ALLOWED = {(S.DRAFT,S.AWAITING_APPROVAL),(S.DRAFT,S.CANCELLED),
           (S.AWAITING_APPROVAL,S.APPROVED),(S.AWAITING_APPROVAL,S.CANCELLED),
           (S.APPROVED,S.RUNNING),(S.APPROVED,S.CANCELLED),
           (S.RUNNING,S.SUCCEEDED),(S.RUNNING,S.FAILED)}


@pytest.mark.parametrize('current,target', list(product(S,S)))
def test_transition_matrix(current,target):
    if (current,target) in ALLOWED:
        assert transition(current,target) is target
    else:
        with pytest.raises(ValueError,match='transition denied'):
            transition(current,target)


@pytest.mark.parametrize('current,target', [(None,S.RUNNING),(S.DRAFT,'approved')])
def test_invalid_state(current,target):
    with pytest.raises(ValueError,match='Invalid workflow state'):
        transition(current,target)
