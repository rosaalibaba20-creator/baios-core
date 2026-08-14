class InMemoryOutboxRepository:
    # InMemoryOutboxRepository = مخزن موقت پیام‌های Outbox در حافظه

    def __init__(self):
        # __init__ = سازنده مخزن

        self._messages = {}
        # _messages = محل نگهداری پیام‌ها
        # کلید = message_id
        # مقدار = OutboxMessage

    def save(self, message):
        # save = ذخیره پیام
        # message = پیام Outbox

        self._messages[
            message.message_id
        ] = message
        # ذخیره پیام بر اساس شناسه یکتا

        return message
        # بازگرداندن پیام ذخیره‌شده

    def get_by_id(self, message_id):
        # get_by_id = بازیابی پیام بر اساس شناسه
        # message_id = شناسه پیام

        return self._messages.get(
            message_id
        )
        # get = دریافت پیام یا None در صورت نبودن

    def get_unprocessed(self):
        # get_unprocessed = دریافت پیام‌های پردازش‌نشده

        return [
            message
            for message in self._messages.values()
            if not message.is_processed()
        ]
        # فقط پیام‌هایی که هنوز پردازش نشده‌اند