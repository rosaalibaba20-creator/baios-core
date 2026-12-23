from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from domains.customer_club.activity import Activity, ActivityKind
from domains.customer_club.events import ClubActivityRecorded, ClubMemberEnrolled
from domains.customer_club.membership import Member, normalize_mobile
from domains.customer_club.report import ClubReport
from infrastructure.outbox.outbox_message import OutboxMessage


_REPORT_TIME_ZONE = ZoneInfo("Asia/Tehran")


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
        return self.unit_of_work.run(lambda: self.enroll_in_transaction(mobile, first_name, consent=consent, request_id=request_id))

    def enroll_in_transaction(self, mobile, first_name, *, consent, request_id):
        if not self.unit_of_work.is_active():
            raise RuntimeError("Active unit of work required for enrollment")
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
                    member.member_id,
                    event_id=str(uuid4()),
                    occurred_at=member.joined_at,
                    correlation_id=request_id,
                )
                self.outbox_repository.save(OutboxMessage.from_event(event, request_id=request_id))
            return stored

        return operation()

    def lookup(self, mobile: str) -> Member | None:
        return self.repository.get_by_mobile(normalize_mobile(mobile))

    def record_activity(
        self, member_id: UUID, activity_id: UUID, kind: ActivityKind, *, request_id: UUID,
    ) -> Activity:
        def operation():
            stored, _ = self.record_activity_in_transaction(
                member_id, activity_id, kind, request_id=request_id)
            return stored
        return self.unit_of_work.run(operation)

    def record_activity_in_transaction(
        self, member_id: UUID, activity_id: UUID, kind: ActivityKind, *, request_id: UUID,
    ):
        """Shared activity and Outbox contract; caller owns the active unit of work."""
        if not self.unit_of_work.is_active():
            raise RuntimeError("Active unit of work required for activity")
        if kind not in ("purchase", "visit"):
            raise ValueError("Invalid activity kind")
        if not self.repository.member_exists(member_id):
            raise MemberNotFound
        activity = Activity(activity_id, member_id, kind, datetime.now(UTC))
        inserted, stored = self.repository.insert_activity(activity)
        if not inserted:
            if (stored.member_id, stored.kind) != (member_id, kind):
                raise ActivityConflict
            return stored, None
        event = ClubActivityRecorded(
            member_id,
            activity_id,
            kind,
            event_id=str(uuid4()),
            occurred_at=activity.recorded_at,
            correlation_id=request_id,
        )
        self.outbox_repository.save(OutboxMessage.from_event(event, request_id=request_id))
        return stored, event

    def history(self, member_id: UUID, *, limit: int, offset: int) -> list[Activity]:
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Invalid history limit")
        if type(offset) is not int or not 0 <= offset <= 2147483647:
            raise ValueError("Invalid history offset")
        if not self.repository.member_exists(member_id):
            raise MemberNotFound
        return self.repository.list_activities(member_id, limit=limit, offset=offset)

    def report(self, from_date: date, to_date: date) -> ClubReport:
        return self.repository.report(*_report_bounds(from_date, to_date))

    def reports(self, *periods: tuple[date, date]) -> list[ClubReport]:
        bounds = [_report_bounds(*period) for period in periods]
        if hasattr(self.repository, "reports"):
            return self.repository.reports(*bounds)
        return [self.repository.report(*bound) for bound in bounds]


def _report_bounds(from_date: date, to_date: date) -> tuple[datetime, datetime]:
    if from_date > to_date or to_date == date.max:
        raise ValueError("Invalid report dates")
    starts_at = datetime.combine(from_date, time.min, tzinfo=_REPORT_TIME_ZONE)
    ends_at = datetime.combine(to_date + timedelta(days=1), time.min, tzinfo=_REPORT_TIME_ZONE)
    return starts_at, ends_at
