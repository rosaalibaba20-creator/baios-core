from datetime import datetime, timezone
from uuid import UUID
# datetime = تاریخ و زمان
# timezone = مدیریت منطقه زمانی

from shared.events.domain_event import DomainEvent


class OutboxMessage:
    # OutboxMessage = پیام ذخیره‌شده در صندوق خروجی

    def __init__(
        self,
        message_id,
        event_type,
        payload,
        max_attempts=3,
        *,
        created_at=None,
        request_id: UUID | None = None,
    ):
        # message_id = شناسه یکتای پیام
        # event_type = نوع رویداد
        # payload = اطلاعات رویداد
        # max_attempts = حداکثر تعداد تلاش مجاز

        self.message_id = message_id
        # ذخیره شناسه پیام

        self.event_type = event_type
        # ذخیره نوع Event

        self.payload = payload
        # ذخیره Payload

        self.created_at = created_at if created_at is not None else datetime.now(timezone.utc)
        self.request_id = request_id
        # زمان ایجاد پیام

        self.processed_at = None
        # زمان پردازش موفق

        self.processed = False
        # وضعیت پردازش

        self.attempt_count = 0
        # تعداد تلاش‌های انجام‌شده

        self.max_attempts = max_attempts
        # حداکثر تعداد تلاش مجاز

        self.last_error = None
        # آخرین خطای ثبت‌شده

        self.dead_letter = False
        # dead_letter = خارج‌شدن پیام از چرخه Retry عادی

    @classmethod
    def from_event(cls, event: DomainEvent, *, request_id: UUID | None = None):
        if event.event_id is None:
            raise ValueError("An Outbox event requires an event ID")
        return cls(
            message_id=event.event_id,
            event_type=event.event_type,
            payload=event.to_payload(),
            created_at=event.occurred_at,
            request_id=request_id,
        )

    def mark_as_processed(self):
        # mark_as_processed = علامت‌گذاری پردازش موفق

        self.processed = True
        # پیام پردازش شده است

        self.processed_at = datetime.now(
            timezone.utc
        )
        # ثبت زمان پردازش موفق

        self.last_error = None
        # پاک کردن خطای قبلی

    def record_attempt(self):
        # record_attempt = ثبت یک تلاش

        self.attempt_count += 1
        # افزایش شمارنده تلاش

    def record_failure(self, error):
        # record_failure = ثبت شکست

        # PostgreSQL text fields cannot store NUL characters.
        self.last_error = str(error).replace("\x00", "\\0")

        if self.attempt_count >= self.max_attempts:
            # اگر تعداد تلاش‌ها به سقف مجاز رسیده باشد

            self.dead_letter = True
            # پیام وارد Dead Letter می‌شود

    def is_processed(self):
        # is_processed = بررسی پردازش‌شدن

        return self.processed
        # وضعیت پردازش

    def has_failed(self):
        # has_failed = بررسی وجود خطا

        return self.last_error is not None
        # True یعنی خطا ثبت شده است

    def is_dead_letter(self):
        # is_dead_letter = بررسی وضعیت Dead Letter

        return self.dead_letter
        # وضعیت Dead Letter

    def can_retry(self):
        # can_retry = بررسی امکان Retry

        return (
            not self.processed
            and self.processed_at is None
            and not self.dead_letter
            and 0 <= self.attempt_count < self.max_attempts
        )
        # فقط پیام‌های پردازش‌نشده و غیر Dead Letter
        # که هنوز سقف تلاششان تمام نشده است
        # اجازه Retry دارند
