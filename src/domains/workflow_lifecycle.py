"""Pure workflow lifecycle policy; authorization and persistence belong to adapters."""
from enum import Enum
from types import MappingProxyType


class WorkflowState(Enum):
    DRAFT = 'draft'
    AWAITING_APPROVAL = 'awaiting_approval'
    APPROVED = 'approved'
    RUNNING = 'running'
    SUCCEEDED = 'succeeded'
    FAILED = 'failed'
    CANCELLED = 'cancelled'


_TRANSITIONS = MappingProxyType({
    WorkflowState.DRAFT: frozenset({WorkflowState.AWAITING_APPROVAL, WorkflowState.CANCELLED}),
    WorkflowState.AWAITING_APPROVAL: frozenset({WorkflowState.APPROVED, WorkflowState.CANCELLED}),
    WorkflowState.APPROVED: frozenset({WorkflowState.RUNNING, WorkflowState.CANCELLED}),
    WorkflowState.RUNNING: frozenset({WorkflowState.SUCCEEDED, WorkflowState.FAILED}),
})


def transition(current: WorkflowState, target: WorkflowState) -> WorkflowState:
    if not isinstance(current, WorkflowState) or not isinstance(target, WorkflowState):
        raise ValueError('Invalid workflow state')
    if target not in _TRANSITIONS.get(current, frozenset()):
        raise ValueError('Workflow transition denied')
    return target
