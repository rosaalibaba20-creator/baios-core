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


class FailingDispatcher:
    # FailingDispatcher = Dispatcher عمداً خراب

    def __init__(self):
        # __init__ = سازنده

        self.attempts = 0
        # attempts = تعداد تلاش‌های ارسال

    def dispatch(self, event):
        # dispatch = ارسال Event

        self.attempts += 1
        # افزایش تعداد تلاش

        raise RuntimeError(
            "Dispatcher unavailable"
        )
        # شکست عمدی Dispatcher


def create_message(message_id):
    # create_message = ساخت پیام آزمایشی

    return OutboxMessage(
        message_id=message_id,
        # شناسه پیام

        event_type="ContractCreated",
        # نوع Event

        payload={
            "contract_id": "C-RETRY",
        },
        # اطلاعات Event
    )


def test_outbox_processor_marks_message_processed_after_success():
    # = آزمون پردازش موفق پیام

    repository = InMemoryOutboxRepository()
    # repository = مخزن Outbox

    dispatcher = SpyDispatcher()
    # dispatcher = Dispatcher موفق

    message = create_message(
        "MSG-4001"
    )
    # ساخت پیام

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
    # پردازش پیام

    assert processed_count == 1
    # یک پیام باید موفق شود

    assert dispatcher.events
    # باید Event منتشر شده باشد

    assert message.is_processed() is True
    # پیام باید پردازش‌شده باشد

    assert message.attempt_count == 1
    # فقط یک تلاش انجام شده است

    assert message.last_error is None
    # نباید خطایی وجود داشته باشد

    assert (
        len(repository.get_unprocessed()) == 0
    )
    # دیگر پیام پردازش‌نشده‌ای وجود ندارد


def test_outbox_processor_keeps_message_when_dispatch_fails():
    # = آزمون باقی ماندن پیام هنگام شکست Dispatcher

    repository = InMemoryOutboxRepository()
    # repository = مخزن Outbox

    dispatcher = FailingDispatcher()
    # dispatcher = Dispatcher خراب

    message = create_message(
        "MSG-4002"
    )
    # ساخت پیام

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
    # تلاش برای پردازش

    assert processed_count == 0
    # هیچ پیام موفقی نباید وجود داشته باشد

    assert dispatcher.attempts == 1
    # یک تلاش برای Dispatch انجام شده است

    assert message.is_processed() is False
    # پیام نباید پردازش‌شده باشد

    assert message.attempt_count == 1
    # شمارنده تلاش باید یک باشد

    assert message.has_failed() is True
    # پیام باید دارای خطا باشد

    assert message.last_error == (
        "Dispatcher unavailable"
    )
    # بررسی متن خطا

    assert (
        len(repository.get_unprocessed()) == 1
    )
    # پیام باید برای Retry باقی مانده باشد


def test_outbox_processor_retries_message_on_next_run():
    # = آزمون تلاش مجدد در اجرای بعدی

    repository = InMemoryOutboxRepository()
    # repository = مخزن Outbox

    message = create_message(
        "MSG-4003"
    )
    # ساخت پیام

    repository.save(
        message
    )
    # ذخیره پیام

    failing_dispatcher = FailingDispatcher()
    # Dispatcher شکست‌خورده

    processor = OutboxProcessor(
        repository,
        failing_dispatcher,
    )
    # ساخت Processor

    processor.process_pending()
    # تلاش اول

    assert message.attempt_count == 1
    # یک تلاش انجام شده

    assert message.is_processed() is False
    # هنوز پردازش نشده

    successful_dispatcher = SpyDispatcher()
    # Dispatcher سالم برای Retry

    retry_processor = OutboxProcessor(
        repository,
        successful_dispatcher,
    )
    # Processor جدید با Dispatcher سالم

    processed_count = (
        retry_processor.process_pending()
    )
    # اجرای Retry

    assert processed_count == 1
    # Retry باید موفق شود

    assert message.attempt_count == 2
    # مجموع تلاش‌ها باید دو باشد

    assert message.is_processed() is True
    # پیام اکنون پردازش شده است

    assert message.last_error is None
    # خطای قبلی باید پاک شده باشد

    assert (
        len(repository.get_unprocessed()) == 0
    )
    # دیگر پیام پردازش‌نشده وجود ندارد