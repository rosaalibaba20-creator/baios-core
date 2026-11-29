import pytest
from domains.customer_club.membership import normalize_mobile

@pytest.mark.parametrize(("raw", "expected"), [
    ("09121234567", "+989121234567"),
    ("۰۹۱۲۱۲۳۴۵۶۷", "+989121234567"),
    ("۰۹۱۲۱۲34567", "+989121234567"),
    ("+989121234567", "+989121234567"),
    ("+۹۸۹۱۲۱۲۳۴۵۶۷", "+989121234567"),
])
def test_normalize_phone_accepts_persian_ascii_and_supported_prefixes(raw, expected):
    assert normalize_mobile(raw) == expected

@pytest.mark.parametrize("raw", [
    "", "0912123456", "091212345678", "08121234567",
    "+98912123456", "+9891212345678", "+98121234567",
    "0912-123-4567", "0912123456A", "+9891212345A7",
])
def test_normalize_phone_rejects_malformed_numbers(raw):
    with pytest.raises(ValueError):
        normalize_mobile(raw)
