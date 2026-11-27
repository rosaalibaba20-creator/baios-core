from datetime import UTC, datetime
from uuid import UUID, uuid4

from domains.customer_club.events import ClubMemberEnrolled
from domains.customer_club.membership import Member, normalize_mobile
from infrastructure.outbox.outbox_message import OutboxMessage


class MembershipConsentRequired(ValueError):
    pass


class CustomerClub:
    def __init__(self, repository, unit_of_work, outbox_repository):
        self.repository = repository
        self.unit_of_work = unit_of_work
        self.outbox_repository = outbox_repository

    def enroll(
        self, mobile: str, first_name: str | None, *, consent: bool, request_id: UUID,
    ) -> Member:
        if consent is not True:
            raise MembershipConsentRequired
        member = Member(
            uuid4(), normalize_mobile(mobile),
            (first_name or "").strip() or None,
            datetime.now(UTC),
        )

        def operation():
            stored = self.repository.insert_member(member)
            if stored.member_id == member.member_id:
                event = ClubMemberEnrolled(
                    member.member_id, event_id=str(uuid4()), occurred_at=member.joined_at,
                )
                self.outbox_repository.save(OutboxMessage.from_event(event, request_id=request_id))
            return stored

        return self.unit_of_work.run(operation)
