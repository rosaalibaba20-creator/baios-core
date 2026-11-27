from datetime import UTC
from uuid import UUID

from domains.customer_club.activity import Activity

from domains.customer_club.membership import Member


class InMemoryCustomerClubRepository:
    def __init__(self, store):
        self.store = store

    def insert_member(self, member: Member) -> Member:
        with self.store.table("club_members") as members:
            return members.setdefault(member.mobile, member)

    def get_by_mobile(self, mobile: str) -> Member | None:
        with self.store.table("club_members") as members:
            return members.get(mobile)

    def member_exists(self, member_id: UUID) -> bool:
        with self.store.table("club_members") as members:
            return any(member.member_id == member_id for member in members.values())

    def insert_activity(self, activity: Activity) -> tuple[bool, Activity]:
        with self.store.table("club_activities") as activities:
            stored = activities.setdefault(activity.activity_id, activity)
            return stored is activity, stored

    def list_activities(self, member_id: UUID, *, limit: int, offset: int) -> list[Activity]:
        with self.store.table("club_activities") as activities:
            entries = sorted(
                (entry for entry in activities.values() if entry.member_id == member_id),
                key=lambda entry: (entry.recorded_at, entry.activity_id),
                reverse=True,
            )
        return entries[offset:offset + limit]


class PostgresCustomerClubRepository:
    def __init__(self, session):
        self.session = session

    def insert_member(self, member: Member) -> Member:
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO baios_club_members (member_id, mobile, first_name, joined_at)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (mobile) DO NOTHING
                """,
                (member.member_id, member.mobile, member.first_name, member.joined_at),
            )
            if cursor.rowcount:
                return member
        return self.get_by_mobile(member.mobile)

    def get_by_mobile(self, mobile: str) -> Member | None:
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                SELECT member_id, mobile, first_name, joined_at
                FROM baios_club_members WHERE mobile = %s
                """,
                (mobile,),
            )
            row = cursor.fetchone()
        if row is None:
            return None
        row["joined_at"] = row["joined_at"].astimezone(UTC)
        return Member(**row)

    def member_exists(self, member_id: UUID) -> bool:
        with self.session.cursor() as cursor:
            cursor.execute("SELECT 1 FROM baios_club_members WHERE member_id = %s", (member_id,))
            return cursor.fetchone() is not None

    def insert_activity(self, activity: Activity) -> tuple[bool, Activity]:
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO baios_club_activities (activity_id, member_id, kind, recorded_at)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (activity_id) DO NOTHING
                """,
                (activity.activity_id, activity.member_id, activity.kind, activity.recorded_at),
            )
            if cursor.rowcount:
                return True, activity
            cursor.execute(
                """
                SELECT activity_id, member_id, kind, recorded_at
                FROM baios_club_activities WHERE activity_id = %s
                """,
                (activity.activity_id,),
            )
            return False, _activity_from_row(cursor.fetchone())

    def list_activities(self, member_id: UUID, *, limit: int, offset: int) -> list[Activity]:
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                SELECT activity_id, member_id, kind, recorded_at
                FROM baios_club_activities WHERE member_id = %s
                ORDER BY recorded_at DESC, activity_id DESC
                LIMIT %s OFFSET %s
                """,
                (member_id, limit, offset),
            )
            return [_activity_from_row(row) for row in cursor]


def _activity_from_row(row) -> Activity:
    row["recorded_at"] = row["recorded_at"].astimezone(UTC)
    return Activity(**row)
