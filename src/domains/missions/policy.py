"""Fail-closed RBAC and tenant isolation policy for the Mission Engine."""

from types import MappingProxyType
from uuid import UUID

from shared.tenant_context import TenantContext

_MISSION_GRANTS = MappingProxyType({
    ("user", "reader"): frozenset({"mission.read"}),
    ("user", "writer"): frozenset({
        "mission.read",
        "mission.enqueue",
        "mission.submit_approval",
    }),
    ("user", "owner"): frozenset({
        "mission.read",
        "mission.enqueue",
        "mission.submit_approval",
        "mission.approve",
        "mission.execute",
        "mission.complete",
        "mission.fail",
        "mission.cancel",
        "mission.recover",
    }),
})


def authorize_mission_action(
    context: TenantContext | None,
    *,
    actor_kind: str | None,
    role: str | None,
    resource_tenant: UUID,
    action: str,
) -> None:
    """Enforce tenant scope and mission RBAC before any repository access."""
    if context is None or not isinstance(context, TenantContext):
        raise PermissionError("Tenant access denied")
    context.require_tenant(resource_tenant)
    if not all(type(value) is str for value in (actor_kind, role, action)):
        raise PermissionError("Mission access denied")
    if action not in _MISSION_GRANTS.get((actor_kind, role), frozenset()):
        raise PermissionError("Mission access denied")
