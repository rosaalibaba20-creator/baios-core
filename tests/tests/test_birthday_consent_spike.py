from datetime import datetime, timedelta, timezone
from dataclasses import replace
from uuid import UUID
import pytest
from domains.birthday_economy.consent import BirthdayConsent, eligible_with_consent
from domains.birthday_economy.eligibility import BirthdayPreference


CITIZEN = UUID(int=1)
OTHER = UUID(int=2)
NOW = datetime(2026, 12, 4, 12, tzinfo=timezone.utc)
PREF = BirthdayPreference("gregorian", 12, 4)


def grant(**overrides):
    data = dict(citizen_id=CITIZEN, actor_id=CITIZEN,
                purpose="birthday_network_offers", scope="in_app_only",
                policy_version=1, granted_at=NOW-timedelta(days=1),
                expires_at=NOW+timedelta(days=1))
    return BirthdayConsent(**(data | overrides))


def eligible(consent, citizen=CITIZEN, now=NOW, adult=True):
    return eligible_with_consent(citizen, PREF, consent=consent, now=now,
                                 adult_eligible=adult)


def test_valid_grant_and_exact_start():
    assert eligible(grant())
    assert eligible(grant(granted_at=NOW))


def test_missing_and_unrelated_consent_denied():
    assert not eligible(None)
    assert not eligible(True)
    assert not eligible(grant(), citizen=OTHER)


def test_expiry_boundary_and_future_grant():
    assert not eligible(grant(expires_at=NOW))
    assert not eligible(grant(granted_at=NOW+timedelta(seconds=1)))


def test_revoke_is_immutable_and_idempotent():
    original = grant()
    revoked = original.revoke(CITIZEN, now=NOW)
    assert original.revoked_at is None
    assert revoked.revoked_at == NOW
    assert not eligible(revoked)
    assert not eligible(revoked, now=NOW-timedelta(seconds=1))
    assert revoked.revoke(CITIZEN, now=NOW+timedelta(seconds=1)) is revoked


def test_other_actor_cannot_revoke():
    with pytest.raises(PermissionError):
        grant().revoke(OTHER, now=NOW)


@pytest.mark.parametrize("changes", [
    {"purpose": "club_membership"}, {"scope": "direct_contact"},
    {"policy_version": True}, {"policy_version": 2}, {"actor_id": OTHER},
    {"citizen_id": UUID(int=0)}, {"granted_at": NOW.replace(tzinfo=None)},
    {"expires_at": NOW-timedelta(days=2)}, {"revoked_at": NOW-timedelta(days=2)},
])
def test_invalid_grant(changes):
    with pytest.raises(ValueError):
        grant(**changes)


@pytest.mark.parametrize("adult", [False, None, 1, "true"])
def test_consent_does_not_establish_adult_eligibility(adult):
    assert not eligible(grant(), adult=adult)


def test_aware_instant_required():
    with pytest.raises(ValueError):
        eligible(grant(), now=NOW.replace(tzinfo=None))


def test_utc_normalization():
    local = NOW.astimezone(timezone(timedelta(hours=3, minutes=30)))
    assert grant(granted_at=local).granted_at == NOW
    assert eligible(grant(), now=local)


def test_revoke_before_grant_rejected():
    with pytest.raises(ValueError):
        grant().revoke(CITIZEN, now=NOW-timedelta(days=2))


def test_nonbirthday_and_unreviewed_calendar_still_denied():
    for pref in (BirthdayPreference("gregorian", 12, 5),
                 BirthdayPreference("solar_hijri", 9, 13)):
        assert not eligible_with_consent(CITIZEN, pref, consent=grant(),
                                         now=NOW, adult_eligible=True)
