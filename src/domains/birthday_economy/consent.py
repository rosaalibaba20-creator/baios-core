"""Synthetic consent domain model for IN-33, not an authenticated consent store."""
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from uuid import UUID

from domains.birthday_economy.eligibility import BirthdayPreference, is_birthday_candidate


PURPOSE = "birthday_network_offers"
SCOPE = "in_app_only"
POLICY_VERSION = 1


def _instant(value):
    if type(value) is not datetime or value.utcoffset() is None:
        raise ValueError("Aware datetime required")
    return value.astimezone(timezone.utc)


def _identifier(value):
    if not isinstance(value, UUID) or value.int == 0:
        raise ValueError("Nonzero UUID required")


@dataclass(frozen=True, slots=True)
class BirthdayConsent:
    citizen_id: UUID
    actor_id: UUID
    purpose: str
    scope: str
    policy_version: int
    granted_at: datetime
    expires_at: datetime
    revoked_at: datetime | None = None

    def __post_init__(self):
        _identifier(self.citizen_id)
        _identifier(self.actor_id)
        # V1 self-consent only. Delegated grants are not supported.
        if self.actor_id != self.citizen_id:
            raise ValueError("Self consent required")
        if type(self.purpose) is not str or self.purpose != PURPOSE:
            raise ValueError("Invalid consent purpose")
        if type(self.scope) is not str or self.scope != SCOPE:
            raise ValueError("Invalid consent scope")
        if type(self.policy_version) is not int or self.policy_version != POLICY_VERSION:
            raise ValueError("Unsupported policy version")
        start, end = _instant(self.granted_at), _instant(self.expires_at)
        if start >= end:
            raise ValueError("Invalid consent interval")
        object.__setattr__(self, "granted_at", start)
        object.__setattr__(self, "expires_at", end)
        if self.revoked_at is not None:
            revoked = _instant(self.revoked_at)
            if revoked < start:
                raise ValueError("Revocation predates grant")
            object.__setattr__(self, "revoked_at", revoked)

    def allows(self, citizen_id: UUID, *, now: datetime) -> bool:
        _identifier(citizen_id)
        instant = _instant(now)
        return (citizen_id == self.citizen_id
                and self.granted_at <= instant < self.expires_at
                and self.revoked_at is None)

    def revoke(self, actor_id: UUID, *, now: datetime):
        _identifier(actor_id)
        instant = _instant(now)
        if actor_id != self.citizen_id:
            raise PermissionError("Consent actor mismatch")
        if instant < self.granted_at:
            raise ValueError("Revocation predates grant")
        # Never restore or move a previous revocation.
        if self.revoked_at is not None:
            return self
        return replace(self, revoked_at=instant)


def eligible_with_consent(citizen_id: UUID, preference: BirthdayPreference, *,
                          consent: BirthdayConsent | None, now: datetime,
                          adult_eligible: bool) -> bool:
    """Pure evaluation of a supplied synthetic snapshot; not delivery authorization."""
    _identifier(citizen_id)
    instant = _instant(now)
    if type(consent) is not BirthdayConsent or not consent.allows(citizen_id, now=instant):
        return False
    return is_birthday_candidate(preference, now=instant, network_opt_in=True,
                                 adult_eligible=adult_eligible)
