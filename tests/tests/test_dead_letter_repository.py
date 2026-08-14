import pytest
# pytest = ابزار تست


from infrastructure.outbox.outbox_message import OutboxMessage
# OutboxMessage = پیام صندوق خروجی

from infrastructure.outbox.dead_letter_repository import (
    InMemoryDeadLetterRepository,
)
# InMemoryDeadLetterRepository = مخزن Dead Letter


def create_dead_letter_message(
    message_id,
):
    # create_dead_letter_message = ساخت پیام Dead Letter

    message = OutboxMessage(
        message_id=message_id,
        # شناسه پیام

        event_type="ContractCreated",
        # نوع Event

        payload={
            "contract_id": "C-DEAD-001",
        },
        # اطلاعات Event

        max_attempts=1,
        # فقط یک تلاش مجاز
    )

    message.record_attempt()
    # ثبت تلاش

    message.record_failure(
        RuntimeError("Permanent failure")
    )
    # شکست نهایی و تبدیل به Dead Letter

    return message
    # بازگرداندن پیام


def test_dead_letter_repository_saves_and_gets_message():
    # = آزمون ذخیره و بازیابی پیام Dead Letter

    repository = InMemoryDeadLetterRepository()
    # repository = مخزن Dead Letter

    message = create_dead_letter_message(
        "MSG-7001"
    )
    # ساخت پیام

    stored_message = repository.save(
        message
    )
    # ذخیره پیام

    assert stored_message is message
    # باید همان شیء ذخیره‌شده باشد

    found_message = repository.get_by_id(
        "MSG-7001"
    )
    # بازیابی پیام

    assert found_message is message
    # باید همان پیام باشد

    assert found_message.is_dead_letter() is True
    # پیام باید Dead Letter باشد


def test_dead_letter_repository_returns_all_messages():
    # = آزمون دریافت تمام پیام‌های Dead Letter

    repository = InMemoryDeadLetterRepository()
    # repository = مخزن

    message_1 = create_dead_letter_message(
        "MSG-7002"
    )
    # پیام اول

    message_2 = create_dead_letter_message(
        "MSG-7003"
    )
    # پیام دوم

    repository.save(
        message_1
    )
    # ذخیره پیام اول

    repository.save(
        message_2
    )
    # ذخیره پیام دوم

    messages = repository.get_all()
    # دریافت همه پیام‌ها

    assert len(messages) == 2
    # باید دو پیام وجود داشته باشد

    assert message_1 in messages
    # پیام اول باید وجود داشته باشد

    assert message_2 in messages
    # پیام دوم باید وجود داشته باشد


def test_dead_letter_repository_returns_none_for_unknown_message():
    # = آزمون شناسه ناشناخته

    repository = InMemoryDeadLetterRepository()
    # repository = مخزن

    message = repository.get_by_id(
        "UNKNOWN"
    )
    # جستجوی پیام ناشناخته

    assert message is None
    # باید None برگردد


def test_dead_letter_repository_rejects_non_dead_letter_message():
    # = آزمون جلوگیری از ذخیره پیام عادی

    repository = InMemoryDeadLetterRepository()
    # repository = مخزن

    message = OutboxMessage(
        message_id="MSG-7004",
        # شناسه پیام

        event_type="ContractCreated",
        # نوع Event

        payload={
            "contract_id": "C-7004",
        },
        # اطلاعات Event
    )

    with pytest.raises(
        ValueError,
        match="Message is not a dead letter",
    ):
        # پیام هنوز Dead Letter نشده است

        repository.save(
            message
        )
        # تلاش برای ذخیره پیام عادی