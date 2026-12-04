from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest

from domains.customer_club.consent_evidence import ConsentEvidence


@pytest.fixture
def evidence():
    return ConsentEvidence(uuid4(), uuid4(), "club_membership", "v1",
                           "granted", datetime.now(UTC), "seller-01", uuid4())


def test_immutable_record(evidence):
    with pytest.raises(FrozenInstanceError):
        evidence.decision = "withdrawn"
    assert replace(evidence, decision="withdrawn").decision == "withdrawn"


@pytest.mark.parametrize(("field", "value"), [
    ("evidence_id", UUID(int=0)), ("member_id", "invalid"), ("request_id", None),
    ("purpose", ""), ("purpose", "marketing / invalid"),
    ("policy_version", ""), ("policy_version", "x" * 65),
    ("actor_id", ""), ("actor_id", "actor\ninvalid"),
    ("decision", True), ("decision", "unknown"),
    ("recorded_at", datetime(2026, 1, 1)),
    ("recorded_at", datetime(2026, 1, 1, tzinfo=timezone(timedelta(hours=3)))),
])
def test_invalid_metadata_rejected(evidence, field, value):
    with pytest.raises(ValueError):
        replace(evidence, **{field: value})
