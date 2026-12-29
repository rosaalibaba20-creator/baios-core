"""Context sanitization and PII/secret redaction for the AI Gateway."""

import json
import re
from collections.abc import Mapping


_REDACTED = "[REDACTED]"

_SENSITIVE_SUBSTRINGS = (
    "mobile",
    "phone",
    "token",
    "secret",
    "password",
    "passwd",
    "authorization",
    "api_key",
    "apikey",
    "credential",
    "national_id",
    "email",
    "ssn",
)

_SENSITIVE_BOUNDARY_KEY_PATTERN = re.compile(r"(?:^|_)(?:tel|telephone)(?:$|_)")

_PERSIAN_ARABIC_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

_SENSITIVE_VALUE_PATTERNS = (
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/-]+=*"),
    re.compile(r"(?i)\bpostgres(?:ql)?://\S+"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{8,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{12,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{16,}\b"),
    re.compile(r"(?<!\d)(?:(?:\+|00)98|0)?9\d{2}[\s-]?\d{3}[\s-]?\d{4}(?!\d)"),
    re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
)


def _is_sensitive_key(key: str) -> bool:
    normalized = key.strip().lower().replace("-", "_")
    return bool(_SENSITIVE_BOUNDARY_KEY_PATTERN.search(normalized)) or any(
        token in normalized for token in _SENSITIVE_SUBSTRINGS
    )


def _scrub_string(value: str) -> tuple[str, int]:
    cleaned = value.replace("\x00", "")
    normalized = cleaned.translate(_PERSIAN_ARABIC_DIGITS)
    redactions = 0
    for pattern in _SENSITIVE_VALUE_PATTERNS:
        normalized, hits = pattern.subn(_REDACTED, normalized)
        redactions += hits
    if redactions > 0:
        return normalized, redactions
    return cleaned, 0


def _sanitize_mapping(value: Mapping[str, object]) -> tuple[dict[str, object], int]:
    sanitized: dict[str, object] = {}
    total_redacted = 0
    for raw_key, item in value.items():
        cleaned_key, key_redacted = _scrub_string(str(raw_key))
        total_redacted += key_redacted
        if _is_sensitive_key(cleaned_key):
            sanitized[cleaned_key] = _REDACTED
            total_redacted += 1
            continue
        cleaned_item, item_redacted = _sanitize_value(item)
        sanitized[cleaned_key] = cleaned_item
        total_redacted += item_redacted
    return sanitized, total_redacted


def _sanitize_value(value: object) -> tuple[object, int]:
    if value is None or isinstance(value, (bool, int, float)):
        return value, 0
    if isinstance(value, str):
        return _scrub_string(value)
    if isinstance(value, Mapping):
        return _sanitize_mapping(value)
    if isinstance(value, (list, tuple)):
        items = []
        total_redacted = 0
        for item in value:
            cleaned_item, item_redacted = _sanitize_value(item)
            items.append(cleaned_item)
            total_redacted += item_redacted
        return items, total_redacted
    return _scrub_string(str(value))


def sanitize_ai_context(
    context: Mapping[str, object], *, max_chars: int = 2000
) -> tuple[dict[str, object], int]:
    """Redact PII and secrets from AI context and enforce a bounded size."""
    if not isinstance(context, Mapping):
        raise ValueError("AI context must be a mapping")
    if type(max_chars) is not int or max_chars <= 0:
        raise ValueError("max_chars must be positive")
    sanitized, redacted_count = _sanitize_mapping(context)
    encoded = json.dumps(sanitized, ensure_ascii=False, sort_keys=True)
    if len(encoded) > max_chars:
        raise ValueError("AI context exceeds maximum allowed size")
    return sanitized, redacted_count


def contains_sensitive_content(text: str) -> bool:
    """Return True if text contains NUL bytes or recognizable PII/secret patterns."""
    if "\x00" in text:
        return True
    _, redactions = _scrub_string(text)
    return redactions > 0
