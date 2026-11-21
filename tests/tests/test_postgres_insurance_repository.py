from datetime import UTC, date, datetime
from uuid import uuid4

import pytest

from application.use_cases import insurance_renewals
from bootstrap.container import Container
from domains.insurance.policy import Policy


@pytest.mark.postgres
def test_policy_survives_a_nullable_column_added_to_the_schema(postgres_url, monkeypatch):
    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 11, 21, 12, tzinfo=UTC).astimezone(tz)

    monkeypatch.setattr(insurance_renewals, "datetime", FixedDateTime)
    container = Container(postgres_url)
    today = date(2026, 11, 21)
    original = Policy("SYNTHETIC-ROLLOUT", today, today)
    renewals = container.insurance_renewals
    assert renewals.register(original) == original

    session = container.database_provider.session
    with session.cursor() as cursor:
        cursor.execute("ALTER TABLE baios_insurance_policies ADD COLUMN rollout_note text")

    assert renewals.register(original) == original
    assert renewals.daily() == (today, [original])

    request_id = uuid4()
    confirmed = renewals.confirm(original.policy_id, actor_id="synthetic-operator", request_id=request_id)
    assert confirmed.followed_up_by == "synthetic-operator"
    assert confirmed.followed_up_at.tzinfo == UTC
    assert renewals.confirm(
        original.policy_id, actor_id="second-operator", request_id=uuid4(),
    ) == confirmed
    message, = container.outbox_repository.get_unprocessed()
    assert message.request_id == request_id
