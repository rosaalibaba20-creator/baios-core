from dataclasses import replace
from uuid import uuid4

import pytest

from domains.app_factory.manifest import AppManifest, ManifestError, allocate_ad_revenue


def draft(**changes):
    values = dict(app_id=uuid4(), tenant_id=uuid4(), domain_pack="retail",
                  brand_name="بوتیک نمونه", brand_color="#237B68",
                  capabilities=("customer_club", "catalog"))
    values.update(changes)
    return AppManifest(**values)


def test_shared_contract_two_brands():
    a = draft()
    b = draft(domain_pack="studio", brand_name="آتلیه نمونه",
              capabilities=("customer_club", "booking"))
    assert a.tenant_id != b.tenant_id and a.brand_name != b.brand_name
    assert a.schema_version == b.schema_version == 1


@pytest.mark.parametrize("change", [
    {"schema_version": 2}, {"template_version": True}, {"locale": "en"},
    {"domain_pack": "unknown"}, {"brand_name": " "}, {"brand_color": "red"},
    {"capabilities": ("catalog",)}, {"capabilities": ("customer_club", "booking")},
    {"capabilities": ("customer_club", "customer_club")},
    {"capabilities": ["customer_club"]}, {"plan": "unknown"},
    {"publisher_opt_in": 1}, {"ad_slots": ("home_partner",)},
    {"publisher_opt_in": True, "ad_slots": ("unknown",)},
    {"publisher_opt_in": True, "ad_slots": ("home_partner", "home_partner")},
    {"publisher_opt_in": True, "plan": "pro", "ad_slots": ("home_partner",)},
])
def test_invalid_manifest(change):
    with pytest.raises(ManifestError):
        draft(**change)


def test_scope_and_entitlements():
    a = draft()
    a.validate_scope(authorized_tenant_id=a.tenant_id,
                     authorized_capabilities=frozenset(a.capabilities))
    with pytest.raises(ManifestError):
        a.validate_scope(authorized_tenant_id=uuid4(),
                         authorized_capabilities=frozenset(a.capabilities))
    with pytest.raises(ManifestError):
        a.validate_scope(authorized_tenant_id=a.tenant_id,
                         authorized_capabilities=frozenset({"customer_club"}))


def test_ad_policy_fail_closed():
    a = draft(publisher_opt_in=True, ad_slots=("home_partner",))
    args = dict(slot="home_partner", campaign_active=True, direct_competitor=False)
    assert a.permits_network_ad(**args)
    assert not a.permits_network_ad(**(args | {"campaign_active": False}))
    assert not a.permits_network_ad(**(args | {"direct_competitor": True}))
    assert a.permits_network_ad(**(args | {"direct_competitor": True,
                                           "competitor_permission": True}))
    assert not a.permits_network_ad(**(args | {"campaign_active": "true"}))
    assert not a.permits_network_ad(**(args | {"slot": "receipt_partner"}))
    assert not replace(a, plan="pro", ad_slots=()).permits_network_ad(**args)
    assert not replace(a, publisher_opt_in=False, ad_slots=()).permits_network_ad(**args)


@pytest.mark.parametrize("amount,bps,expected", [
    (1_000_000, 3000, (700_000, 300_000)),
    (1, 3000, (1, 0)), (0, 3000, (0, 0)),
    (100, 10000, (0, 100)), (100, 0, (100, 0)),
])
def test_allocation(amount, bps, expected):
    assert allocate_ad_revenue(amount, bps) == expected
    assert sum(expected) == amount


@pytest.mark.parametrize("amount,bps", [(-1, 3000), (True, 3000),
    (100, -1), (100, 10001), (100, False), (1.5, 3000)])
def test_invalid_allocation(amount, bps):
    with pytest.raises(ValueError):
        allocate_ad_revenue(amount, bps)
