from datetime import UTC, datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from domains.customer_club.activity import Activity
from domains.customer_club.membership import Member
from domains.customer_club.report import ClubReport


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

    def report(self, starts_at: datetime, ends_at: datetime) -> ClubReport:
        report, = self.reports((starts_at, ends_at))
        return report

    def reports(self, *periods: tuple[datetime, datetime]) -> list[ClubReport]:
        with self.store.table("club_members") as members, self.store.table("club_activities") as activities:
            member_rows = list(members.values())
            activity_rows = list(activities.values())
        tehran = ZoneInfo("Asia/Tehran")
        earliest: dict[UUID, datetime] = {}
        for entry in activity_rows:
            earliest[entry.member_id] = min(
                earliest.get(entry.member_id, entry.recorded_at), entry.recorded_at,
            )

        def summarize(starts_at: datetime, ends_at: datetime) -> ClubReport:
            new_members = sum(starts_at <= member.joined_at < ends_at for member in member_rows)
            in_period = [
                entry for entry in activity_rows if starts_at <= entry.recorded_at < ends_at
            ]
            return ClubReport(
                new_members=new_members,
                purchases=sum(entry.kind == "purchase" for entry in in_period),
                visits=sum(entry.kind == "visit" for entry in in_period),
                returning_members=len({
                    entry.member_id for entry in in_period
                    if earliest[entry.member_id].astimezone(tehran).date() < entry.recorded_at.astimezone(tehran).date()
                }),
            )

        return [summarize(*period) for period in periods]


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
        existing = self.get_by_mobile(member.mobile)
        if existing is None:
            raise RuntimeError("Member disappeared during enrollment. Retry the request.")
        return existing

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

    def report(self, starts_at: datetime, ends_at: datetime) -> ClubReport:
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    (SELECT count(*) FROM baios_club_members
                     WHERE joined_at >= %(start)s AND joined_at < %(end)s) AS new_members,
                    count(*) FILTER (WHERE activity.kind = 'purchase') AS purchases,
                    count(*) FILTER (WHERE activity.kind = 'visit') AS visits,
                    count(DISTINCT activity.member_id) FILTER (WHERE EXISTS (
                        SELECT 1 FROM baios_club_activities AS earlier
                        WHERE earlier.member_id = activity.member_id
                          AND earlier.recorded_at < date_trunc('day', activity.recorded_at, 'Asia/Tehran')
                    )) AS returning_members
                FROM baios_club_activities AS activity
                WHERE activity.recorded_at >= %(start)s AND activity.recorded_at < %(end)s
                """,
                {"start": starts_at, "end": ends_at},
            )
            return ClubReport(**cursor.fetchone())

    def reports(self, *periods: tuple[datetime, datetime]) -> list[ClubReport]:
        if not periods:
            return []
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                SELECT summary.*
                FROM unnest(%s::timestamptz[], %s::timestamptz[])
                    WITH ORDINALITY AS period(starts_at, ends_at, period_number)
                CROSS JOIN LATERAL (
                    SELECT
                        (SELECT count(*) FROM baios_club_members
                         WHERE joined_at >= period.starts_at AND joined_at < period.ends_at) AS new_members,
                        count(*) FILTER (WHERE activity.kind = 'purchase') AS purchases,
                        count(*) FILTER (WHERE activity.kind = 'visit') AS visits,
                        count(DISTINCT activity.member_id) FILTER (WHERE EXISTS (
                            SELECT 1 FROM baios_club_activities AS earlier
                            WHERE earlier.member_id = activity.member_id
                              AND earlier.recorded_at < date_trunc('day', activity.recorded_at, 'Asia/Tehran')
                        )) AS returning_members
                    FROM baios_club_activities AS activity
                    WHERE activity.recorded_at >= period.starts_at AND activity.recorded_at < period.ends_at
                ) AS summary
                ORDER BY period.period_number
                """,
                ([start for start, _ in periods], [end for _, end in periods]),
            )
            return [ClubReport(**row) for row in cursor]


def _activity_from_row(row) -> Activity:
    row["recorded_at"] = row["recorded_at"].astimezone(UTC)
    return Activity(**row)
