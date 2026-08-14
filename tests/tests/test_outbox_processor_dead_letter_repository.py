from infrastructure.outbox.outbox_message import OutboxMessage
# OutboxMessage = پیام صندوق خروجی

from infrastructure.outbox.outbox_repository import (
    InMemoryOutboxRepository,
)
# InMemoryOutboxRepository = مخزن Outbox

from infrastructure.outbox.dead_letter_repository import (
    InMemoryDeadLetterRepository,
)
# InMemoryDeadLetterRepository = مخزن Dead Letter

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
            "Permanent failure"
        )
        # شکست دائمی


def create_message(
    message_id,
):
    # create_message = ساخت پیام آزمایشی

    return OutboxMessage(
        message_id=message_id,
        # شناسه پیام

        event_type="ContractCreated",
        # نوع Event

        payload={
            "contract_id": "C-DEAD-REPO",
        },
        # اطلاعات قرارداد

        max_attempts=2,
        # فقط دو تلاش مجاز
    )


def test_processor_moves_dead_letter_to_repository():
    # = آزمون انتقال خودکار پیام به Dead Letter Repository

    repository = InMemoryOutboxRepository()
    # repository = مخزن Outbox

    dead_letter_repository = (
        InMemoryDeadLetterRepository()
    )
    # dead_letter_repository = مخزن Dead Letter

    dispatcher = FailingDispatcher()
    # dispatcher = Dispatcher خراب

    message = create_message(
        "MSG-8001"
    )
    # ساخت پیام

    repository.save(
        message
    )
    # ذخیره پیام در Outbox

    processor = OutboxProcessor(
        repository,
        dispatcher,
        dead_letter_repository,
    )
    # ساخت Processor با هر دو Repository

    processor.process_pending()
    # تلاش اول

    assert message.is_dead_letter() is False
    # هنوز Dead Letter نشده

    processor.process_pending()
    # تلاش دوم

    assert message.is_dead_letter() is True
    # اکنون Dead Letter شده است

    stored_dead_letter = (
        dead_letter_repository.get_by_id(
            "MSG-8001"
        )
    )
    # بازیابی پیام از Dead Letter Repository

    assert stored_dead_letter is message
    # باید همان پیام باشد

    assert stored_dead_letter.is_dead_letter() is True
    # وضعیت باید Dead Letter باشد

    assert stored_dead_letter.attempt_count == 2
    # دو تلاش انجام شده است

    assert (
        stored_dead_letter.last_error
        == "Permanent failure"
    )
    # آخرین خطا باید حفظ شده باشد


def test_dead_letter_message_is_not_processed_again():
    # = آزمون عدم پردازش مجدد پیام Dead Letter

    repository = InMemoryOutboxRepository()
    # repository = مخزن Outbox

    dead_letter_repository = (
        InMemoryDeadLetterRepository()
    )
    # مخزن Dead Letter

    dispatcher = FailingDispatcher()
    # Dispatcher خراب

    message = create_message(
        "MSG-8002"
    )
    # ساخت پیام

    repository.save(
        message
    )
    # ذخیره پیام

    processor = OutboxProcessor(
        repository,
        dispatcher,
        dead_letter_repository,
    )
    # ساخت Processor

    processor.process_pending()
    # تلاش اول

    processor.process_pending()
    # تلاش دوم و رسیدن به Dead Letter

    assert dispatcher.attempts == 2
    # فقط دو تلاش مجاز انجام شده

    processor.process_pending()
    # اجرای دوباره Processor

    assert dispatcher.attempts == 2
    # نباید تلاش سوم انجام شود

    stored_dead_letter = (
        dead_letter_repository.get_by_id(
            "MSG-8002"
        )
    )
    # دریافت پیام Dead Letter

    assert stored_dead_letter is message
    # پیام باید در مخزن Dead Letter باشد


def test_processor_without_dead_letter_repository_still_handles_failure():
    # = آزمون سازگاری Processor بدون Dead Letter Repository

    repository = InMemoryOutboxRepository()
    # repository = مخزن Outbox

    dispatcher = FailingDispatcher()
    # dispatcher = Dispatcher خراب

    message = create_message(
        "MSG-8003"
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
    # Processor بدون Dead Letter Repository

    processor.process_pending()
    # تلاش اول

    processor.process_pending()
    # تلاش دوم

    assert message.is_dead_letter() is True
    # پیام باید Dead Letter شود

    assert dispatcher.attempts == 2
    # فقط دو تلاش انجام شده

    assert (
        len(repository.get_unprocessed())
        == 1
    )
    # پیام همچنان در Outbox باقی می‌ماند