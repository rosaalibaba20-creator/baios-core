"""Application authorization for an explicitly scoped action, before data access."""

from uuid import UUID

from shared.role_policy import require_permission
from shared.tenant_context import TenantContext


def authorize_tenant_action(
    context: TenantContext | None,
    *,
    actor_kind: str | None,
    role: str,
    resource_tenant: UUID,
    action: str,
) -> None:
    if context is None or actor_kind is None:
        raise PermissionError("Tenant access denied")
    context.require_tenant(resource_tenant)
    require_permission(actor_kind, role, action)
