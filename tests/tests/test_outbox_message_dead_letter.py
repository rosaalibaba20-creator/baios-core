from infrastructure.outbox.outbox_message import OutboxMessage
# OutboxMessage = پیام صندوق خروجی


def create_message():
    # create_message = ساخت پیام آزمایشی

    return OutboxMessage(
        message_id="MSG-5001",
        # شناسه پیام

        event_type="ContractCreated",
        # نوع Event

        payload={
            "contract_id": "C-5001",
        },
        # اطلاعات قرارداد

        max_attempts=3,
        # حداکثر سه تلاش
    )


def test_outbox_message_allows_retry_before_max_attempts():
    # = آزمون امکان Retry قبل از رسیدن به سقف

    message = create_message()
    # ساخت پیام

    message.record_attempt()
    # تلاش اول

    message.record_failure(
        RuntimeError("Temporary failure")
    )
    # ثبت شکست اول

    assert message.attempt_count == 1
    # یک تلاش انجام شده

    assert message.is_dead_letter() is False
    # هنوز Dead Letter نیست

    assert message.can_retry() is True
    # هنوز امکان Retry وجود دارد


def test_outbox_message_becomes_dead_letter_after_max_attempts():
    # = آزمون ورود پیام به Dead Letter

    message = create_message()
    # ساخت پیام

    message.record_attempt()
    # تلاش اول

    message.record_failure(
        RuntimeError("Failure 1")
    )
    # شکست اول

    message.record_attempt()
    # تلاش دوم

    message.record_failure(
        RuntimeError("Failure 2")
    )
    # شکست دوم

    message.record_attempt()
    # تلاش سوم

    message.record_failure(
        RuntimeError("Failure 3")
    )
    # شکست سوم

    assert message.attempt_count == 3
    # سه تلاش انجام شده

    assert message.is_dead_letter() is True
    # پیام باید Dead Letter شده باشد

    assert message.can_retry() is False
    # دیگر نباید Retry شود

    assert message.last_error == "Failure 3"
    # آخرین خطا باید باقی بماند


def test_processed_message_is_not_dead_letter():
    # = آزمون اینکه پیام موفق Dead Letter نشود

    message = create_message()
    # ساخت پیام

    message.record_attempt()
    # تلاش اول

    message.mark_as_processed()
    # پردازش موفق

    assert message.is_processed() is True
    # پیام پردازش شده

    assert message.is_dead_letter() is False
    # نباید Dead Letter باشد

    assert message.can_retry() is False
    # پیام موفق نباید دوباره Retry شود


def test_dead_letter_message_keeps_last_error():
    # = آزمون حفظ آخرین خطا در Dead Letter

    message = create_message()
    # ساخت پیام

    message.record_attempt()
    # تلاش اول

    message.record_failure(
        RuntimeError("Failure 1")
    )
    # شکست اول

    message.record_attempt()
    # تلاش دوم

    message.record_failure(
        RuntimeError("Failure 2")
    )
    # شکست دوم

    message.record_attempt()
    # تلاش سوم

    message.record_failure(
        RuntimeError("Permanent failure")
    )
    # شکست نهایی

    assert message.is_dead_letter() is True
    # بررسی Dead Letter

    assert message.last_error == (
        "Permanent failure"
    )
    # آخرین خطا باید حفظ شود