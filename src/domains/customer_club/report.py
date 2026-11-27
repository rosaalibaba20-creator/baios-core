from dataclasses import dataclass


@dataclass(frozen=True)
class ClubReport:
    new_members: int
    purchases: int
    visits: int
    returning_members: int
