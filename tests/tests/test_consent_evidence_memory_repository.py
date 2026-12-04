from datetime import UTC, datetime
from uuid import uuid4
from dataclasses import replace

import pytest

from bootstrap.container import Container
from domains.customer_club.consent_evidence import ConsentEvidence
from infrastructure.repositories.consent_evidence_repository import InMemoryConsentEvidenceRepository


@pytest.fixture
def setup():
    container = Container(backend="memory")
    repo = InMemoryConsentEvidenceRepository(container.database_provider.session.store)
    member = container.customer_club.enroll("09000000001", None, consent=True, request_id=uuid4())
    evidence = ConsentEvidence(uuid4(), member.member_id, "club_membership", "v1",
                               "granted", datetime.now(UTC), "seller-01", uuid4())
    return container, repo, evidence


def test_append_requires_transaction(setup):
    _, repo, evidence = setup
    with pytest.raises(RuntimeError):
        repo.append(evidence)
    assert repo.get(evidence.evidence_id) is None


def test_committed_evidence_and_duplicate_rejection(setup):
    container, repo, evidence = setup
    container.unit_of_work.run(lambda: repo.append(evidence))
    assert repo.get(evidence.evidence_id) == evidence
    with pytest.raises(ValueError, match="Duplicate"):
        container.unit_of_work.run(lambda: repo.append(replace(evidence, decision="withdrawn")))
    assert repo.get(evidence.evidence_id) == evidence


def test_missing_member_rejected(setup):
    container, repo, evidence = setup
    with pytest.raises(ValueError, match="Unknown member"):
        container.unit_of_work.run(lambda: repo.append(replace(evidence, member_id=uuid4())))
    assert repo.get(evidence.evidence_id) is None


def test_rollback_discards_evidence(setup):
    container, repo, evidence = setup
    def operation():
        repo.append(evidence)
        assert repo.get(evidence.evidence_id) == evidence
        raise RuntimeError("synthetic failure")
    with pytest.raises(RuntimeError, match="synthetic failure"):
        container.unit_of_work.run(operation)
    assert repo.get(evidence.evidence_id) is None
