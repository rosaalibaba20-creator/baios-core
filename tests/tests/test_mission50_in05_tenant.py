from types import SimpleNamespace
from uuid import UUID, uuid4
import pytest
from infrastructure.outcome_identity_gateway import OutcomeIdentityGateway


@pytest.mark.parametrize('tenant', [UUID(int=0), str(UUID(int=0))])
def test_nil_tenant_rejected(monkeypatch, tenant):
    monkeypatch.setenv('BAIOS_IN05_SYNTHETIC_ONLY', '1')
    core = SimpleNamespace(database_provider=SimpleNamespace(backend='postgresql'))
    with pytest.raises(ValueError, match='Nonzero tenant required'):
        OutcomeIdentityGateway(core, {}, tenant)


def test_nonzero_tenant_accepted(monkeypatch):
    monkeypatch.setenv('BAIOS_IN05_SYNTHETIC_ONLY', '1')
    core = SimpleNamespace(database_provider=SimpleNamespace(backend='postgresql'))
    tenant = uuid4()
    assert OutcomeIdentityGateway(core, {}, tenant).tenant == tenant
