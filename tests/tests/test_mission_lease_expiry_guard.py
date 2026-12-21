"""Regression tests for the mission lease-expiry guard.

Audit finding (2026-12-17, still open on main 2026-12-21): ``complete``
checked only the lease owner, not the lease expiry. A worker whose lease
had expired — and whose mission may already have been recovered and
re-claimed — could still complete, fail, or requeue the mission.

These tests use synthetic identifiers only; no customer data, no secrets.
"""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from domains.missions.mission import Mission, MissionRiskLevel, MissionStatus

NOW = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)
LEASE_SECONDS = 60


def _claimed_mission(worker_id):
    mission = Mission.create(
        tenant_id=uuid4(),
        mission_id=uuid4(),
        mission_key="L4-LEASE-001",
        title="Synthetic lease guard rehearsal",
        agent_level="A1",
        risk_level=MissionRiskLevel.LOW,
        requires_approval=False,
        requester_id=uuid4(),
        now=NOW,
    )
    approved = mission.approve(approver_id=mission.requester_id, now=NOW)
    return approved.claim(worker_id=worker_id, lease_seconds=LEASE_SECONDS, now=NOW)


def test_complete_within_live_lease_still_succeeds():
    worker = uuid4()
    claimed = _claimed_mission(worker)
    completed = claimed.complete(
        worker_id=worker,
        checkpoint_ref="synthetic-checkpoint",
        now=NOW + timedelta(seconds=LEASE_SECONDS - 1),
    )
    assert completed.status is MissionStatus.SUCCEEDED
    assert completed.lease_owner is None
    assert completed.lease_expires_at is None


def test_complete_at_expiry_instant_is_rejected():
    worker = uuid4()
    claimed = _claimed_mission(worker)
    with pytest.raises(PermissionError, match="lease has expired"):
        claimed.complete(
            worker_id=worker,
            checkpoint_ref="synthetic-checkpoint",
            now=NOW + timedelta(seconds=LEASE_SECONDS),
        )


def test_complete_after_expiry_is_rejected_and_mission_stays_running():
    worker = uuid4()
    claimed = _claimed_mission(worker)
    with pytest.raises(PermissionError, match="lease has expired"):
        claimed.complete(
            worker_id=worker,
            checkpoint_ref="synthetic-checkpoint",
            now=NOW + timedelta(hours=1),
        )
    assert claimed.status is MissionStatus.RUNNING
    assert claimed.lease_owner == worker


def test_fail_or_requeue_after_expiry_is_rejected():
    worker = uuid4()
    claimed = _claimed_mission(worker)
    with pytest.raises(PermissionError, match="lease has expired"):
        claimed.fail_or_requeue(
            actor_id=worker,
            reason="synthetic failure",
            allow_requeue=True,
            now=NOW + timedelta(seconds=LEASE_SECONDS + 1),
        )


def test_fail_or_requeue_within_live_lease_still_succeeds():
    worker = uuid4()
    claimed = _claimed_mission(worker)
    requeued = claimed.fail_or_requeue(
        actor_id=worker,
        reason="synthetic failure",
        allow_requeue=True,
        now=NOW + timedelta(seconds=30),
    )
    assert requeued.status is MissionStatus.APPROVED
    assert requeued.lease_owner is None


def test_wrong_worker_is_still_rejected_with_owner_message():
    worker = uuid4()
    claimed = _claimed_mission(worker)
    with pytest.raises(PermissionError, match="Active lease owner"):
        claimed.complete(
            worker_id=uuid4(),
            checkpoint_ref="synthetic-checkpoint",
            now=NOW + timedelta(seconds=30),
        )


def test_expired_lease_can_still_be_recovered_then_reclaimed():
    worker = uuid4()
    claimed = _claimed_mission(worker)
    after_expiry = NOW + timedelta(seconds=LEASE_SECONDS + 1)
    recovered = claimed.recover_stale_lease(now=after_expiry)
    assert recovered.status is MissionStatus.APPROVED
    next_worker = uuid4()
    reclaimed = recovered.claim(
        worker_id=next_worker, lease_seconds=LEASE_SECONDS, now=after_expiry
    )
    completed = reclaimed.complete(
        worker_id=next_worker,
        checkpoint_ref="synthetic-checkpoint",
        now=after_expiry + timedelta(seconds=30),
    )
    assert completed.status is MissionStatus.SUCCEEDED
