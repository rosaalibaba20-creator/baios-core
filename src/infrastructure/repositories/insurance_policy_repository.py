from datetime import UTC

from domains.insurance.policy import Policy
from infrastructure.database.memory_store import InMemoryStore


_POLICY_COLUMNS = "policy_id, start_date, end_date, followed_up_at, followed_up_by"


class InMemoryPolicyRepository:
    def __init__(self, store=None):
        self.store = store if store is not None else InMemoryStore()

    def insert_if_absent(self, policy):
        with self.store.table("insurance_policies") as policies:
            if policy.policy_id in policies:
                return False
            policies[policy.policy_id] = policy
            return True

    def get(self, policy_id, *, for_update=False):
        with self.store.table("insurance_policies") as policies:
            return policies.get(policy_id)

    def list_due(self, today, deadline):
        with self.store.table("insurance_policies") as policies:
            due = [
                policy for policy in policies.values()
                if policy.start_date <= today <= policy.end_date <= deadline
            ]
        return sorted(due, key=lambda policy: (policy.end_date, policy.policy_id))

    def count_expired_follow_ups(self, from_date, to_date, time_zone):
        with self.store.table("insurance_policies") as policies:
            expired = on_time = 0
            for policy in policies.values():
                if from_date <= policy.end_date <= to_date:
                    expired += 1
                    if (
                        policy.followed_up_at is not None
                        and policy.followed_up_at.astimezone(time_zone).date() <= policy.end_date
                    ):
                        on_time += 1
            return expired, on_time

    def save_follow_up(self, policy):
        with self.store.table("insurance_policies") as policies:
            policies[policy.policy_id] = policy


class PostgresPolicyRepository:
    def __init__(self, session):
        self.session = session

    def insert_if_absent(self, policy):
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO baios_insurance_policies (policy_id, start_date, end_date)
                VALUES (%s, %s, %s)
                ON CONFLICT (policy_id) DO NOTHING RETURNING policy_id
                """,
                (policy.policy_id, policy.start_date, policy.end_date),
            )
            return cursor.fetchone() is not None

    def get(self, policy_id, *, for_update=False):
        query = f"SELECT {_POLICY_COLUMNS} FROM baios_insurance_policies WHERE policy_id = %s"
        if for_update:
            query += " FOR UPDATE"
        with self.session.cursor() as cursor:
            cursor.execute(query, (policy_id,))
            row = cursor.fetchone()
        return _stored_policy(row) if row is not None else None

    def list_due(self, today, deadline):
        with self.session.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT {_POLICY_COLUMNS} FROM baios_insurance_policies
                WHERE start_date <= %s AND end_date BETWEEN %s AND %s
                ORDER BY end_date, policy_id
                """,
                (today, today, deadline),
            )
            return [_stored_policy(row) for row in cursor]

    def count_expired_follow_ups(self, from_date, to_date, time_zone):
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                SELECT count(*) AS expired,
                       count(*) FILTER (
                           WHERE (followed_up_at AT TIME ZONE %s)::date <= end_date
                       ) AS on_time
                FROM baios_insurance_policies
                WHERE end_date BETWEEN %s AND %s
                """,
                (time_zone.key, from_date, to_date),
            )
            counts = cursor.fetchone()
            return counts["expired"], counts["on_time"]

    def save_follow_up(self, policy):
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                UPDATE baios_insurance_policies
                SET followed_up_at = %s, followed_up_by = %s
                WHERE policy_id = %s
                """,
                (policy.followed_up_at, policy.followed_up_by, policy.policy_id),
            )


def _stored_policy(row):
    followed_up_at = row["followed_up_at"]
    if followed_up_at is not None:
        row["followed_up_at"] = followed_up_at.astimezone(UTC)
    return Policy(**row)
