import re
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


_PERSIAN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")


def normalize_mobile(value: str) -> str:
    mobile = value.strip().translate(_PERSIAN_DIGITS)
    if not re.fullmatch(r"(?:0|\+98)9[0-9]{9}", mobile):
        raise ValueError("Invalid mobile format")
    return "+98" + mobile[-10:]


@dataclass(frozen=True)
class Member:
    member_id: UUID
    mobile: str
    first_name: str | None
    joined_at: datetime
