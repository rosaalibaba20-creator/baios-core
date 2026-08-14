from infrastructure.outbox.outbox_message import OutboxMessage
# OutboxMessage = پیام صندوق خروجی

from infrastructure.outbox.outbox_repository import (
    InMemoryOutboxRepository,
)
# InMemoryOutboxRepository = مخزن موقت Outbox


def test_outbox_repository_save_and_get():
    # test_outbox_repository_save_and_get
    # = آزمون ذخیره و بازیابی پیام Outbox

    repository = InMemoryOutboxRepository()
    # repository = مخزن پیام‌ها

    message = OutboxMessage(
        message_id="MSG-1001",
        # message_id = شناسه پیام

        event_type="ContractCreated",
        # event_type = نوع رویداد

        payload={
            "contract_id": "C-1001",
        },
        # payload = اطلاعات رویداد
    )

    stored_message = repository.save(
        message
    )
    # stored_message = پیام ذخیره‌شده

    assert stored_message is message
    # بررسی اینکه همان شیء ذخیره شده است

    found_message = repository.get_by_id(
        "MSG-1001"
    )
    # found_message = پیام بازیابی‌شده

    assert found_message is message
    # بررسی بازیابی همان پیام

    assert found_message.payload[
        "contract_id"
    ] == "C-1001"
    # بررسی اطلاعات قرارداد


def test_outbox_repository_returns_only_unprocessed_messages():
    # = آزمون دریافت فقط پیام‌های پردازش‌نشده

    repository = InMemoryOutboxRepository()
    # repository = مخزن پیام‌ها

    message_1 = OutboxMessage(
        message_id="MSG-1002",
        # message_id = شناسه پیام

        event_type="ContractCreated",
        # event_type = نوع رویداد

        payload={
            "contract_id": "C-1002",
        },
        # payload = اطلاعات رویداد
    )

    message_2 = OutboxMessage(
        message_id="MSG-1003",
        # message_id = شناسه پیام

        event_type="ContractCreated",
        # event_type = نوع رویداد

        payload={
            "contract_id": "C-1003",
        },
        # payload = اطلاعات رویداد
    )

    repository.save(
        message_1
    )
    # ذخیره پیام اول

    repository.save(
        message_2
    )
    # ذخیره پیام دوم

    message_1.mark_as_processed()
    # mark_as_processed = علامت‌گذاری پیام اول به‌عنوان پردازش‌شده

    unprocessed_messages = (
        repository.get_unprocessed()
    )
    # unprocessed_messages = پیام‌های پردازش‌نشده

    assert len(
        unprocessed_messages
    ) == 1
    # فقط یک پیام باید باقی مانده باشد

    assert unprocessed_messages[0] is message_2
    # پیام دوم هنوز پردازش نشده است


def test_outbox_repository_returns_none_for_unknown_message():
    # = آزمون بازیابی شناسه‌ای که وجود ندارد

    repository = InMemoryOutboxRepository()
    # repository = مخزن پیام‌ها

    message = repository.get_by_id(
        "UNKNOWN"
    )
    # message = پیام پیدا‌شده

    assert message is None
    # پیام ناشناخته باید None باشد