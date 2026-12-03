"""Initial App Factory domain contract; no I/O, authentication or release authority."""
from dataclasses import dataclass
from re import fullmatch
from uuid import UUID


class ManifestError(ValueError):
    """Rejected draft configuration."""


# Initial versioned catalog. These identifiers are not proof of runtime support.
_CATALOG = {
    "retail": frozenset({"customer_club", "catalog"}),
    "studio": frozenset({"customer_club", "booking"}),
}
_SLOTS = frozenset({"home_partner", "receipt_partner"})


@dataclass(frozen=True, slots=True)
class AppManifest:
    app_id: UUID
    tenant_id: UUID
    domain_pack: str
    brand_name: str
    brand_color: str
    capabilities: tuple[str, ...]
    plan: str = "free"
    publisher_opt_in: bool = False
    ad_slots: tuple[str, ...] = ()
    schema_version: int = 1
    template_version: int = 1
    locale: str = "fa-IR"

    def __post_init__(self):
        if not isinstance(self.app_id, UUID) or not isinstance(self.tenant_id, UUID):
            raise ManifestError("UUID identifiers required")
        if (type(self.schema_version) is not int or self.schema_version != 1
                or type(self.template_version) is not int or self.template_version != 1
                or self.locale != "fa-IR"):
            raise ManifestError("Unsupported manifest version or locale")
        if not isinstance(self.domain_pack, str) or self.domain_pack not in _CATALOG:
            raise ManifestError("Unknown domain pack")
        if not isinstance(self.brand_name, str) or not 1 <= len(self.brand_name.strip()) <= 100:
            raise ManifestError("Invalid brand name")
        if not isinstance(self.brand_color, str) or not fullmatch(r"#[0-9a-fA-F]{6}", self.brand_color):
            raise ManifestError("Invalid brand color")
        if (type(self.capabilities) is not tuple
                or any(not isinstance(c, str) for c in self.capabilities)
                or len(set(self.capabilities)) != len(self.capabilities)
                or "customer_club" not in self.capabilities
                or not set(self.capabilities) <= _CATALOG[self.domain_pack]):
            raise ManifestError("Invalid capability selection")
        if self.plan not in ("free", "pro") or type(self.publisher_opt_in) is not bool:
            raise ManifestError("Invalid advertising policy")
        if (type(self.ad_slots) is not tuple
                or any(not isinstance(s, str) for s in self.ad_slots)
                or len(self.ad_slots) > 2
                or len(set(self.ad_slots)) != len(self.ad_slots)
                or not set(self.ad_slots) <= _SLOTS):
            raise ManifestError("Invalid advertising slots")
        if self.ad_slots and (self.plan != "free" or not self.publisher_opt_in):
            raise ManifestError("Network ads require free plan and publisher opt-in")

    def validate_scope(self, *, authorized_tenant_id: UUID,
                       authorized_capabilities: frozenset[str]) -> None:
        """Call only with server-established scope and entitlements, never client claims."""
        if not isinstance(authorized_tenant_id, UUID) or authorized_tenant_id != self.tenant_id:
            raise ManifestError("Tenant scope mismatch")
        if not isinstance(authorized_capabilities, frozenset) or not set(self.capabilities) <= authorized_capabilities:
            raise ManifestError("Capability entitlement required")

    def permits_network_ad(self, *, slot: str, campaign_active: bool,
                           direct_competitor: bool,
                           competitor_permission: bool = False) -> bool:
        """Draft policy check; caller must supply trusted current campaign/publisher facts."""
        if any(type(v) is not bool for v in
               (campaign_active, direct_competitor, competitor_permission)):
            return False
        return (self.plan == "free" and self.publisher_opt_in
                and slot in self.ad_slots and campaign_active
                and (not direct_competitor or competitor_permission))


def allocate_ad_revenue(amount: int, publisher_basis_points: int) -> tuple[int, int]:
    """Pure integer allocation in one agreed minor unit; not a ledger or payment."""
    if type(amount) is not int or amount < 0:
        raise ValueError("Nonnegative integer amount required")
    if type(publisher_basis_points) is not int or not 0 <= publisher_basis_points <= 10_000:
        raise ValueError("Invalid publisher share")
    publisher = amount * publisher_basis_points // 10_000
    return amount - publisher, publisher
