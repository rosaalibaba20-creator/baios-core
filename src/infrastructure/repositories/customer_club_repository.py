from datetime import UTC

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
