"""Consent-aware, tenant-scoped Business Memory domain entities and invariants."""

import re
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID


MemoryKind = Literal["preference", "instruction", "policy_note", "operational_fact"]
_VALID_KINDS = frozenset({"preference", "instruction", "policy_note", "operational_fact"})
_KEY_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_.:-]{0,63}$")
_PURPOSE_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,63}$")
_PERSIAN_ARABIC_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_FORBIDDEN_VALUE_PATTERNS = (
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/-]+=*"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{8,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{12,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{16,}\b"),
    re.compile(r"(?<!\d)(?:(?:\+|00)98|0)?9\d{2}[\s-]?\d{3}[\s-]?\d{4}(?!\d)"),
    re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
)


def _require_nonzero_uuid(value: object, name: str) -> UUID:
    if not isinstance(value, UUID) or value.int == 0:
        raise ValueError(f"{name} must be a nonzero UUID")
    return value


def _require_utc_datetime(value: object, name: str) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise ValueError(f"{name} must be a timezone-aware datetime")
    return value.astimezone(UTC)


def _require_clean_text(value: object, name: str, *, max_length: int) -> str:
    if not isinstance(value, str) or "\x00" in value:
        raise ValueError(f"{name} must be a clean string")
    stripped = value.strip()
    if not stripped or len(stripped) > max_length:
        raise ValueError(f"{name} must be 1-{max_length} characters")
    return stripped


def _reject_sensitive_value(value: str) -> None:
    normalized = value.translate(_PERSIAN_ARABIC_DIGITS)
    for pattern in _FORBIDDEN_VALUE_PATTERNS:
        if pattern.search(normalized):
            raise ValueError("Business memory value must not contain raw PII or secrets")


@dataclass(frozen=True)
class MemoryConsent:
    """Explicit, purpose-bound, revocable consent governing a business memory entry."""

    consent_id: UUID
    purpose: str
    policy_version: str
    granted_by: UUID
    granted_at: datetime
    expires_at: datetime | None = None
    revoked_at: datetime | None = None
    revoked_by: UUID | None = None

    def __post_init__(self) -> None:
        _require_nonzero_uuid(self.consent_id, "consent_id")
        _require_nonzero_uuid(self.granted_by, "granted_by")
        if not isinstance(self.purpose, str) or not _PURPOSE_PATTERN.fullmatch(self.purpose):
            raise ValueError("Invalid consent purpose")
        version = _require_clean_text(self.policy_version, "policy_version", max_length=32)
        object.__setattr__(self, "policy_version", version)

        granted_at = _require_utc_datetime(self.granted_at, "granted_at")
        object.__setattr__(self, "granted_at", granted_at)

        if self.expires_at is not None:
            expires_at = _require_utc_datetime(self.expires_at, "expires_at")
            if expires_at <= granted_at:
                raise ValueError("expires_at must be after granted_at")
            object.__setattr__(self, "expires_at", expires_at)

        if (self.revoked_at is None) != (self.revoked_by is None):
            raise ValueError("revoked_at and revoked_by must be set together")
        if self.revoked_at is not None:
            revoked_at = _require_utc_datetime(self.revoked_at, "revoked_at")
            _require_nonzero_uuid(self.revoked_by, "revoked_by")
            object.__setattr__(self, "revoked_at", revoked_at)

    def is_active(self, *, at: datetime, required_purpose: str | None = None) -> bool:
        """Fail closed unless consent is active, unrevoked, unexpired, and purpose-matched."""
        now = _require_utc_datetime(at, "at")
        if now < self.granted_at:
            return False
        if self.revoked_at is not None:
            return False
        if self.expires_at is not None and now >= self.expires_at:
            return False
        if required_purpose is not None and self.purpose != required_purpose:
            return False
        return True

    def revoke(self, *, actor_id: UUID, at: datetime) -> "MemoryConsent":
        """Irreversibly revoke consent; repeated revocation preserves the original audit metadata."""
        _require_nonzero_uuid(actor_id, "actor_id")
        revoked_at = _require_utc_datetime(at, "at")
        if self.revoked_at is not None:
            return self
        return replace(self, revoked_at=revoked_at, revoked_by=actor_id)


@dataclass(frozen=True)
class MemoryEntry:
    """Tenant-isolated, consent-governed business memory record."""

    memory_id: UUID
    tenant_id: UUID
    subject_id: UUID | None
    kind: MemoryKind
    key: str
    value: str
    consent: MemoryConsent
    created_by: UUID
    created_at: datetime
    updated_at: datetime

    def __post_init__(self) -> None:
        _require_nonzero_uuid(self.memory_id, "memory_id")
        _require_nonzero_uuid(self.tenant_id, "tenant_id")
        _require_nonzero_uuid(self.created_by, "created_by")
        if self.subject_id is not None:
            _require_nonzero_uuid(self.subject_id, "subject_id")
        if self.kind not in _VALID_KINDS:
            raise ValueError("Invalid memory kind")
        if not isinstance(self.key, str) or not _KEY_PATTERN.fullmatch(self.key):
            raise ValueError("Invalid memory key")
        cleaned_value = _require_clean_text(self.value, "value", max_length=2000)
        _reject_sensitive_value(cleaned_value)
        object.__setattr__(self, "value", cleaned_value)
        if not isinstance(self.consent, MemoryConsent):
            raise ValueError("consent must be a MemoryConsent instance")
        created_at = _require_utc_datetime(self.created_at, "created_at")
        updated_at = _require_utc_datetime(self.updated_at, "updated_at")
        if updated_at < created_at:
            raise ValueError("updated_at cannot precede created_at")
        object.__setattr__(self, "created_at", created_at)
        object.__setattr__(self, "updated_at", updated_at)

    def with_revoked_consent(self, *, actor_id: UUID, at: datetime) -> "MemoryEntry":
        """Return a copy with irreversibly revoked consent."""
        revoked_consent = self.consent.revoke(actor_id=actor_id, at=at)
        if revoked_consent is self.consent:
            return self
        if revoked_consent.revoked_at is None:
            raise RuntimeError("Revocation requires a timestamp")
        updated_at = max(self.updated_at, revoked_consent.revoked_at)
        return replace(self, consent=revoked_consent, updated_at=updated_at)
