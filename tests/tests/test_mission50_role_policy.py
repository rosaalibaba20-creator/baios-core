import pytest
from shared.role_policy import require_permission


@pytest.mark.parametrize('kind,role,action', [
    ('user','reader','member.lookup'), ('user','writer','member.lookup'),
    ('user','writer','member.enroll'), ('user','writer','activity.record'),
    ('user','owner','report.aggregate'),
])
def test_explicit_grants(kind, role, action):
    assert require_permission(kind, role, action) is None


@pytest.mark.parametrize('kind,role,action', [
    ('user','reader','member.enroll'), ('user','writer','report.aggregate'),
    ('user','owner','member.lookup'), ('service','owner','report.aggregate'),
    ('service','writer','activity.record'), ('user','unknown','member.lookup'),
    ('user','owner','unknown'), (None,'owner','report.aggregate'),
    ('user',[], 'member.lookup'), ('user','owner',None),
])
def test_default_denial(kind, role, action):
    with pytest.raises(PermissionError):
        require_permission(kind, role, action)
