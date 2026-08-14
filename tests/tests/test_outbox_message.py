from infrastructure.outbox.outbox_message import OutboxMessage
# OutboxMessage = پیام صندوق خروجی


def test_outbox_message_starts_as_unprocessed():
    # test_outbox_message_starts_as_unprocessed
    # = آزمون اینکه پیام جدید هنوز پردازش نشده است

    message = OutboxMessage(
        message_id="MSG-001",
        # message_id = شناسه پیام

        event_type="ContractCreated",
        # event_type = نوع رویداد

        payload={
            "contract_id": "C-1001",
        },
        # payload = اطلاعات رویداد
    )

    assert message.message_id == "MSG-001"
    # بررسی شناسه پیام

    assert message.event_type == "ContractCreated"
    # بررسی نوع رویداد

    assert message.payload["contract_id"] == "C-1001"
    # بررسی اطلاعات قرارداد

    assert message.is_processed() is False
    # پیام جدید نباید پردازش‌شده باشد

    assert message.processed_at is None
    # زمان پردازش نیز باید خالی باشد


def test_outbox_message_can_be_marked_as_processed():
    # test_outbox_message_can_be_marked_as_processed
    # = آزمون علامت‌گذاری پیام به‌عنوان پردازش‌شده

    message = OutboxMessage(
        message_id="MSG-002",
        # message_id = شناسه پیام

        event_type="ContractCreated",
        # event_type = نوع رویداد

        payload={
            "contract_id": "C-1002",
        },
        # payload = اطلاعات رویداد
    )

    message.mark_as_processed()
    # mark_as_processed = علامت‌گذاری پیام به‌عنوان پردازش‌شده

    assert message.is_processed() is True
    # پیام باید پردازش‌شده باشد

    assert message.processed_at is not None
    # زمان پردازش باید ثبت شده باشد