"""Candidate policy for club adapters; does not authenticate callers."""
from types import MappingProxyType

_GRANTS = MappingProxyType({
    ('user', 'reader'): frozenset({'member.lookup', 'memory.read'}),
    ('user', 'writer'): frozenset({
        'member.lookup', 'member.enroll', 'activity.record', 'consent.withdraw',
        'memory.read', 'memory.write', 'memory.revoke',
    }),
    ('user', 'owner'): frozenset({
        'report.aggregate',
        'memory.read', 'memory.write', 'memory.revoke',
    }),
})


def require_permission(actor_kind: str, role: str, action: str) -> None:
    if not all(type(value) is str for value in (actor_kind, role, action)):
        raise PermissionError('Access denied')
    if action not in _GRANTS.get((actor_kind, role), frozenset()):
        raise PermissionError('Access denied')
