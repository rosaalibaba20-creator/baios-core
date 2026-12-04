from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from bootstrap.container import Container
from domains.customer_club.consent_evidence import ConsentEvidence
from infrastructure.database.schemas import postgres_schema
from infrastructure.repositories.consent_evidence_repository import PostgresConsentEvidenceRepository

pytestmark = pytest.mark.postgres


def test_postgres_consent_transaction_boundaries(postgres_url):
    container = Container(postgres_url)
    repo = PostgresConsentEvidenceRepository(container.database_provider.session)
    member = container.customer_club.enroll("09000000001", None, consent=True, request_id=uuid4())
    evidence = ConsentEvidence(uuid4(), member.member_id, "club_membership", "v1",
                               "granted", datetime.now(UTC), "seller-01", uuid4())
    with pytest.raises(RuntimeError):
        repo.append(evidence)
    assert repo.get(evidence.evidence_id) is None
    container.unit_of_work.run(lambda: repo.append(evidence))
    assert repo.get(evidence.evidence_id) == evidence
    with pytest.raises(ValueError, match="Duplicate"):
        container.unit_of_work.run(lambda: repo.append(replace(evidence, decision="withdrawn")))
    assert repo.get(evidence.evidence_id) == evidence
    orphan = replace(evidence, evidence_id=uuid4(), member_id=uuid4())
    with pytest.raises(ValueError, match="Unknown member"):
        container.unit_of_work.run(lambda: repo.append(orphan))
    assert repo.get(orphan.evidence_id) is None
    rolled_back = replace(evidence, evidence_id=uuid4())
    def fail():
        repo.append(rolled_back)
        assert repo.get(rolled_back.evidence_id) == rolled_back
        raise RuntimeError("synthetic rollback")
    with pytest.raises(RuntimeError, match="synthetic rollback"):
        container.unit_of_work.run(fail)
    assert repo.get(rolled_back.evidence_id) is None


def test_upgrade_from_eight_preserves_legacy_member_without_inferred_consent(empty_postgres_url, monkeypatch):
    container = Container(empty_postgres_url)
    session = container.database_provider.session
    with monkeypatch.context() as patch:
        patch.setattr(postgres_schema, "_MIGRATIONS", postgres_schema._MIGRATIONS[:8])
        container.unit_of_work.run(lambda: postgres_schema.initialize_postgres_schema(session))
    member = container.customer_club.enroll("09000000002", None, consent=True, request_id=uuid4())
    assert not container.database_provider.is_ready()
    container.unit_of_work.run(lambda: postgres_schema.initialize_postgres_schema(session))
    assert container.database_provider.is_ready()
    assert container.customer_club.lookup("09000000002") == member
    with session.cursor() as cursor:
        cursor.execute("SELECT count(*) AS n FROM baios_club_consent_evidence")
        assert cursor.fetchone()["n"] == 0
        cursor.execute("SELECT version FROM baios_schema_migrations ORDER BY version")
        assert [row["version"] for row in cursor] == list(range(1, 10))
