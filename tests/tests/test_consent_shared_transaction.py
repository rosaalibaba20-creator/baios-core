"""Exercise shared transactional storage without enabling consent API policy."""
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from bootstrap.container import Container
from domains.customer_club.membership import Member
from domains.customer_club.consent_evidence import ConsentEvidence
from domains.customer_club.events import ClubMemberEnrolled
from infrastructure.outbox.outbox_message import OutboxMessage
from infrastructure.repositories.consent_evidence_repository import (
    InMemoryConsentEvidenceRepository, PostgresConsentEvidenceRepository,
)


@pytest.fixture(params=["memory", pytest.param("postgres", marks=pytest.mark.postgres)])
def resources(request):
    if request.param == "postgres":
        container = Container(request.getfixturevalue("postgres_url"))
        evidence_repo = PostgresConsentEvidenceRepository(container.database_provider.session)
    else:
        container = Container(backend="memory")
        evidence_repo = InMemoryConsentEvidenceRepository(container.database_provider.session.store)
    return container, evidence_repo


@pytest.mark.parametrize("failure", [None, "evidence", "outbox"])
def test_shared_member_consent_outbox_transaction(resources, failure):
    container, evidence_repo = resources
    member_repo = container.customer_club.repository
    now = datetime.now(UTC)
    member = Member(uuid4(), "+989000000001", None, now)
    evidence = ConsentEvidence(uuid4(), member.member_id, "club_membership", "v1",
                               "granted", now, "seller-01", uuid4())
    event = ClubMemberEnrolled(member.member_id, event_id=str(uuid4()), occurred_at=now)
    message = OutboxMessage.from_event(event, request_id=evidence.request_id)

    def operation():
        assert member_repo.insert_member(member) == member
        evidence_repo.append(evidence)
        if failure == "evidence":
            raise RuntimeError("synthetic evidence-stage failure")
        container.outbox_repository.save(message)
        if failure == "outbox":
            raise RuntimeError("synthetic outbox-stage failure")

    if failure:
        with pytest.raises(RuntimeError, match="synthetic"):
            container.unit_of_work.run(operation)
        assert member_repo.get_by_mobile(member.mobile) is None
        assert evidence_repo.get(evidence.evidence_id) is None
        assert container.outbox_repository.get_unprocessed() == []
    else:
        container.unit_of_work.run(operation)
        assert member_repo.get_by_mobile(member.mobile) == member
        assert evidence_repo.get(evidence.evidence_id) == evidence
        stored, = container.outbox_repository.get_unprocessed()
        assert stored.request_id == evidence.request_id
        assert stored.payload == {"member_id": str(member.member_id)}
