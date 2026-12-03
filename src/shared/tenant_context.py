"""Explicit tenant scope for future authenticated adapters; no implicit default."""
from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class TenantContext:
    tenant_id: UUID
    actor_id: UUID

    def __post_init__(self):
        for value in (self.tenant_id, self.actor_id):
            if not isinstance(value, UUID) or value.int == 0:
                raise ValueError('Nonzero UUID required')

    def require_tenant(self, resource_tenant: UUID) -> None:
        if not isinstance(resource_tenant, UUID) or resource_tenant != self.tenant_id:
            raise PermissionError('Tenant access denied')
