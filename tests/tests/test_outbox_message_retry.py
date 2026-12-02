from infrastructure.outbox.outbox_message import OutboxMessage
# OutboxMessage = پیام صندوق خروجی


def test_outbox_message_starts_with_zero_attempts():
    # = آزمون اینکه پیام جدید هیچ تلاشی نداشته باشد

    message = OutboxMessage(
        message_id="MSG-3001",
        # message_id = شناسه پیام

        event_type="ContractCreated",
        # event_type = نوع رویداد

        payload={
            "contract_id": "C-3001",
        },
        # payload = اطلاعات رویداد
    )

    assert message.attempt_count == 0
    # پیام جدید هنوز هیچ تلاشی نداشته است

    assert message.has_failed() is False
    # هنوز خطایی رخ نداده است

    assert message.last_error is None
    # آخرین خطا باید خالی باشد


def test_outbox_message_records_attempts():
    # = آزمون ثبت تلاش‌های پردازش

    message = OutboxMessage(
        message_id="MSG-3002",
        # message_id = شناسه پیام

        event_type="ContractCreated",
        # event_type = نوع رویداد

        payload={
            "contract_id": "C-3002",
        },
        # payload = اطلاعات رویداد
    )

    message.record_attempt()
    # ثبت تلاش اول

    assert message.attempt_count == 1
    # تعداد تلاش‌ها باید یک باشد

    message.record_attempt()
    # ثبت تلاش دوم

    assert message.attempt_count == 2
    # تعداد تلاش‌ها باید دو باشد


def test_outbox_message_records_failure():
    # = آزمون ثبت خطای پردازش

    message = OutboxMessage(
        message_id="MSG-3003",
        # message_id = شناسه پیام

        event_type="ContractCreated",
        # event_type = نوع رویداد

        payload={
            "contract_id": "C-3003",
        },
        # payload = اطلاعات رویداد
    )

    message.record_attempt()
    # ثبت تلاش پردازش

    error = RuntimeError(
        "SMS service unavailable"
    )
    # error = خطای آزمایشی سرویس پیامک

    message.record_failure(
        error
    )
    # ثبت شکست

    assert message.attempt_count == 1
    # تعداد تلاش باید یک باشد

    assert message.has_failed() is True
    # پیام باید دارای خطا باشد

    assert message.last_error == (
        "SMS service unavailable"
    )
    # بررسی متن خطا


def test_processed_message_clears_previous_error():
    # = آزمون پاک شدن خطا بعد از پردازش موفق

    message = OutboxMessage(
        message_id="MSG-3004",
        # message_id = شناسه پیام

        event_type="ContractCreated",
        # event_type = نوع رویداد

        payload={
            "contract_id": "C-3004",
        },
        # payload = اطلاعات رویداد
    )

    message.record_attempt()
    # ثبت تلاش

    message.record_failure(
        RuntimeError("Temporary failure")
    )
    # ثبت شکست موقت

    assert message.has_failed() is True
    # ابتدا باید خطا وجود داشته باشد

    message.mark_as_processed()
    # پردازش موفق

    assert message.is_processed() is True
    # پیام پردازش‌شده است

    assert message.last_error is None
    # خطای قبلی باید پاک شده باشد

    assert message.processed_at is not None
    # زمان پردازش باید ثبت شده باشد


def test_retry_rejects_an_unprocessed_message_with_a_delivery_timestamp():
    message = OutboxMessage("synthetic-stamped", "ContractCreated", {})
    assert message.can_retry()

    message.processed_at = message.created_at

    assert not message.can_retry()
