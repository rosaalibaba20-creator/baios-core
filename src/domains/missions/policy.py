"""Fail-closed RBAC and tenant isolation policy for the Mission Engine."""

from uuid import UUID

from application.use_cases.authorize_tenant_action import authorize_tenant_action
from shared.tenant_context import TenantContext


def authorize_mission_action(
    context: TenantContext | None,
    *,
    actor_kind: str | None,
    role: str | None,
    resource_tenant: UUID,
    action: str,
) -> None:
    """Enforce tenant scope and shared mission RBAC before any repository access."""
    if not isinstance(context, TenantContext):
        raise PermissionError("Tenant access denied")
    if type(role) is not str:
        raise PermissionError("Mission access denied")
    authorize_tenant_action(
        context,
        actor_kind=actor_kind,
        role=role,
        resource_tenant=resource_tenant,
        action=action,
    )
