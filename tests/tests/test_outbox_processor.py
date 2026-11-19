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
