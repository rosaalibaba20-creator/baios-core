"""Candidate policy for club adapters; does not authenticate callers."""
from types import MappingProxyType

_MISSION_READER_GRANTS = frozenset({'mission.read'})
_MISSION_WRITER_GRANTS = _MISSION_READER_GRANTS | frozenset({'mission.enqueue', 'mission.submit_approval'})
_MISSION_OWNER_GRANTS = _MISSION_WRITER_GRANTS | frozenset({
    'mission.approve', 'mission.execute', 'mission.complete',
    'mission.fail', 'mission.cancel', 'mission.recover',
})

_GRANTS = MappingProxyType({
    ('user', 'reader'): frozenset({'member.lookup', 'memory.read'}) | _MISSION_READER_GRANTS,
    ('user', 'writer'): frozenset({
        'member.lookup', 'member.enroll', 'activity.record', 'consent.withdraw',
        'memory.read', 'memory.write', 'memory.revoke',
    }) | _MISSION_WRITER_GRANTS,
    ('user', 'owner'): frozenset({
        'report.aggregate', 'recommendation.read',
        'memory.read', 'memory.write', 'memory.revoke',
    }) | _MISSION_OWNER_GRANTS,
})


def require_permission(actor_kind: str, role: str, action: str) -> None:
    if not all(type(value) is str for value in (actor_kind, role, action)):
        raise PermissionError('Access denied')
    if action not in _GRANTS.get((actor_kind, role), frozenset()):
        raise PermissionError('Access denied')
