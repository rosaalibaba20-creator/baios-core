from datetime import UTC, datetime
from uuid import UUID, uuid4

from domains.customer_club.activity import Activity, ActivityKind
from domains.customer_club.events import ClubActivityRecorded, ClubMemberEnrolled
from domains.customer_club.membership import Member, normalize_mobile
from infrastructure.outbox.outbox_message import OutboxMessage


class MembershipConsentRequired(ValueError):
    pass


class MemberNotFound(LookupError):
    pass


class ActivityConflict(ValueError):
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

    def lookup(self, mobile: str) -> Member | None:
        return self.repository.get_by_mobile(normalize_mobile(mobile))

    def record_activity(
        self, member_id: UUID, activity_id: UUID, kind: ActivityKind, *, request_id: UUID,
    ) -> Activity:
        if kind not in ("purchase", "visit"):
            raise ValueError("Invalid activity kind")

        def operation():
            if not self.repository.member_exists(member_id):
                raise MemberNotFound
            activity = Activity(activity_id, member_id, kind, datetime.now(UTC))
            inserted, stored = self.repository.insert_activity(activity)
            if not inserted:
                if (stored.member_id, stored.kind) != (member_id, kind):
                    raise ActivityConflict
                return stored
            event = ClubActivityRecorded(
                member_id, activity_id, kind, event_id=str(uuid4()), occurred_at=activity.recorded_at,
            )
            self.outbox_repository.save(OutboxMessage.from_event(event, request_id=request_id))
            return activity

        return self.unit_of_work.run(operation)

    def history(self, member_id: UUID, *, limit: int, offset: int) -> list[Activity]:
        if not self.repository.member_exists(member_id):
            raise MemberNotFound
        return self.repository.list_activities(member_id, limit=limit, offset=offset)
