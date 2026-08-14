from infrastructure.outbox.outbox_message import OutboxMessage
# OutboxMessage = پیام صندوق خروجی

from infrastructure.outbox.outbox_repository import (
    InMemoryOutboxRepository,
)
# InMemoryOutboxRepository = مخزن Outbox

from infrastructure.outbox.outbox_processor import (
    OutboxProcessor,
)
# OutboxProcessor = پردازشگر Outbox


class FailingDispatcher:
    # FailingDispatcher = Dispatcher عمداً خراب

    def __init__(self):
        # __init__ = سازنده

        self.attempts = 0
        # attempts = تعداد تلاش‌های Dispatch

    def dispatch(self, event):
        # dispatch = ارسال Event

        self.attempts += 1
        # افزایش تعداد تلاش

        raise RuntimeError(
            "Permanent dispatcher failure"
        )
        # خطای دائمی


class SpyDispatcher:
    # SpyDispatcher = Dispatcher آزمایشی موفق

    def __init__(self):
        # __init__ = سازنده

        self.events = []
        # events = Eventهای دریافت‌شده

    def dispatch(self, event):
        # dispatch = ارسال Event

        self.events.append(event)
        # ثبت Event


def create_message(
    message_id,
    max_attempts=3,
):
    # create_message = ساخت پیام آزمایشی

    return OutboxMessage(
        message_id=message_id,
        # شناسه پیام

        event_type="ContractCreated",
        # نوع Event

        payload={
            "contract_id": "C-DEAD",
        },
        # اطلاعات قرارداد

        max_attempts=max_attempts,
        # حداکثر تلاش
    )


def test_processor_moves_message_to_dead_letter_after_max_failures():
    # = آزمون ورود پیام به Dead Letter بعد از شکست‌های متوالی

    repository = InMemoryOutboxRepository()
    # repository = مخزن Outbox

    dispatcher = FailingDispatcher()
    # dispatcher = Dispatcher خراب

    message = create_message(
        "MSG-6001",
        max_attempts=3,
    )
    # ساخت پیام با سه تلاش مجاز

    repository.save(
        message
    )
    # ذخیره پیام

    processor = OutboxProcessor(
        repository,
        dispatcher,
    )
    # ساخت Processor

    processor.process_pending()
    # تلاش اول

    assert message.attempt_count == 1
    # بررسی تلاش اول

    assert message.is_dead_letter() is False
    # هنوز Dead Letter نشده


    processor.process_pending()
    # تلاش دوم

    assert message.attempt_count == 2
    # بررسی تلاش دوم

    assert message.is_dead_letter() is False
    # هنوز Dead Letter نشده


    processor.process_pending()
    # تلاش سوم

    assert message.attempt_count == 3
    # بررسی تلاش سوم

    assert message.is_dead_letter() is True
    # اکنون باید Dead Letter شده باشد

    assert message.is_processed() is False
    # پیام موفق نشده است

    assert dispatcher.attempts == 3
    # دقیقاً سه بار Dispatch انجام شده


def test_processor_does_not_retry_dead_letter_message():
    # = آزمون اینکه پیام Dead Letter دیگر Retry نشود

    repository = InMemoryOutboxRepository()
    # repository = مخزن Outbox

    dispatcher = FailingDispatcher()
    # dispatcher = Dispatcher خراب

    message = create_message(
        "MSG-6002",
        max_attempts=1,
    )
    # پیام فقط یک تلاش مجاز دارد

    repository.save(
        message
    )
    # ذخیره پیام

    processor = OutboxProcessor(
        repository,
        dispatcher,
    )
    # ساخت Processor

    processor.process_pending()
    # اولین و آخرین تلاش

    assert message.is_dead_letter() is True
    # پیام Dead Letter شده

    assert dispatcher.attempts == 1
    # یک بار تلاش شده


    processor.process_pending()
    # اجرای دوباره Processor

    assert dispatcher.attempts == 1
    # نباید تلاش دوم انجام شود

    assert message.attempt_count == 1
    # شمارنده نباید افزایش پیدا کند


def test_processor_processes_retryable_message():
    # = آزمون پردازش پیام قبل از رسیدن به سقف Retry

    repository = InMemoryOutboxRepository()
    # repository = مخزن Outbox

    failing_dispatcher = FailingDispatcher()
    # Dispatcher خراب

    message = create_message(
        "MSG-6003",
        max_attempts=3,
    )
    # ساخت پیام

    repository.save(
        message
    )
    # ذخیره پیام

    processor = OutboxProcessor(
        repository,
        failing_dispatcher,
    )
    # ساخت Processor

    processor.process_pending()
    # اولین تلاش

    assert message.attempt_count == 1
    # یک تلاش انجام شده

    assert message.can_retry() is True
    # هنوز Retry امکان‌پذیر است


def test_processor_does_not_process_already_processed_message():
    # = آزمون نادیده گرفتن پیام پردازش‌شده

    repository = InMemoryOutboxRepository()
    # repository = مخزن Outbox

    dispatcher = SpyDispatcher()
    # Dispatcher موفق

    message = create_message(
        "MSG-6004",
    )
    # ساخت پیام

    message.mark_as_processed()
    # پیام را از قبل پردازش‌شده می‌کنیم

    repository.save(
        message
    )
    # ذخیره پیام

    processor = OutboxProcessor(
        repository,
        dispatcher,
    )
    # ساخت Processor

    processed_count = (
        processor.process_pending()
    )
    # اجرای Processor

    assert processed_count == 0
    # هیچ پردازش جدیدی نباید انجام شود

    assert len(
        dispatcher.events
    ) == 0
    # هیچ Event جدیدی نباید ارسال شود