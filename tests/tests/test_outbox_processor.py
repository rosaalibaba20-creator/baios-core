from infrastructure.outbox.outbox_message import OutboxMessage
# OutboxMessage = پیام صندوق خروجی

from infrastructure.outbox.outbox_repository import (
    InMemoryOutboxRepository,
)
# InMemoryOutboxRepository = مخزن موقت Outbox

from infrastructure.outbox.outbox_processor import (
    OutboxProcessor,
)
# OutboxProcessor = پردازشگر صندوق خروجی


class SpyDispatcher:
    # SpyDispatcher = توزیع‌کننده آزمایشی

    def __init__(self):
        # __init__ = سازنده

        self.events = []
        # events = رویدادهای دریافت‌شده

    def dispatch(self, event):
        # dispatch = ارسال رویداد

        self.events.append(event)
        # ثبت رویداد


def test_outbox_processor_dispatches_pending_messages():
    # = آزمون پردازش پیام‌های در انتظار

    repository = InMemoryOutboxRepository()
    # repository = مخزن Outbox

    dispatcher = SpyDispatcher()
    # dispatcher = توزیع‌کننده آزمایشی

    message = OutboxMessage(
        message_id="MSG-2001",
        # message_id = شناسه پیام

        event_type="ContractCreated",
        # event_type = نوع رویداد

        payload={
            "contract_id": "C-2001",
        },
        # payload = اطلاعات رویداد
    )

    repository.save(
        message
    )
    # ذخیره پیام

    processor = OutboxProcessor(
        repository,
        dispatcher,
    )
    # processor = پردازشگر Outbox

    processed_count = (
        processor.process_pending()
    )
    # process_pending = پردازش پیام‌های در انتظار

    assert processed_count == 1
    # باید یک پیام پردازش شده باشد

    assert len(
        dispatcher.events
    ) == 1
    # باید یک Event منتشر شده باشد

    event = dispatcher.events[0]
    # event = رویداد منتشرشده

    assert event.contract_id == "C-2001"
    # بررسی شناسه قرارداد
    assert event.event_id == message.message_id
    assert event.occurred_at == message.created_at

    assert message.is_processed() is True
    # پیام باید پردازش‌شده باشد

    assert len(
        repository.get_unprocessed()
    ) == 0
    # دیگر پیام پردازش‌نشده‌ای نباید وجود داشته باشد


def test_outbox_processor_ignores_processed_messages():
    # = آزمون نادیده گرفتن پیام‌های قبلاً پردازش‌شده

    repository = InMemoryOutboxRepository()
    # repository = مخزن Outbox

    dispatcher = SpyDispatcher()
    # dispatcher = توزیع‌کننده آزمایشی

    message = OutboxMessage(
        message_id="MSG-2002",
        # message_id = شناسه پیام

        event_type="ContractCreated",
        # event_type = نوع رویداد

        payload={
            "contract_id": "C-2002",
        },
        # payload = اطلاعات رویداد
    )

    message.mark_as_processed()
    # mark_as_processed = علامت‌گذاری به‌عنوان پردازش‌شده

    repository.save(
        message
    )
    # ذخیره پیام

    processor = OutboxProcessor(
        repository,
        dispatcher,
    )
    # processor = پردازشگر Outbox

    processed_count = (
        processor.process_pending()
    )
    # پردازش پیام‌های در انتظار

    assert processed_count == 0
    # هیچ پیام جدیدی نباید پردازش شود

    assert len(
        dispatcher.events
    ) == 0
    # هیچ Event جدیدی نباید منتشر شود


def test_limited_memory_batch_uses_slots_only_for_retryable_messages():
    repository = InMemoryOutboxRepository()
    dispatcher = SpyDispatcher()
    processor = OutboxProcessor(repository, dispatcher)
    payload = {"contract_id": "synthetic-batch-contract"}

    stamped = OutboxMessage("synthetic-stamped", "ContractCreated", payload)
    stamped.processed_at = stamped.created_at
    exhausted = OutboxMessage("synthetic-exhausted", "ContractCreated", payload)
    exhausted.attempt_count = exhausted.max_attempts
    dead_letter = OutboxMessage("synthetic-dead-letter", "ContractCreated", payload)
    dead_letter.dead_letter = True
    ineligible = (stamped, exhausted, dead_letter)
    before = {message.message_id: vars(message).copy() for message in ineligible}
    healthy = OutboxMessage("synthetic-healthy", "ContractCreated", payload)
    for message in (*ineligible, healthy):
        repository.save(message)

    batch = processor.process_batch(limit=1)

    assert (batch.selected, batch.delivered, batch.not_delivered) == (1, 1, 0)
    assert [event.event_id for event in dispatcher.events] == [healthy.message_id]
    assert all(vars(repository.get_by_id(message_id)) == snapshot
               for message_id, snapshot in before.items())
