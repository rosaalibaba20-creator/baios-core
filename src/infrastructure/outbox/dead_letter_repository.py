class InMemoryDeadLetterRepository:
    # InMemoryDeadLetterRepository = مخزن موقت پیام‌های Dead Letter

    def __init__(self):
        # __init__ = سازنده مخزن

        self._messages = {}
        # _messages = محل نگهداری پیام‌های Dead Letter
        # کلید = message_id
        # مقدار = OutboxMessage

    def save(self, message):
        # save = ذخیره پیام Dead Letter

        if not message.is_dead_letter():
            # پیام باید واقعاً Dead Letter شده باشد

            raise ValueError(
                "Message is not a dead letter"
            )
            # اگر پیام Dead Letter نباشد، ذخیره نمی‌شود

        self._messages[
            message.message_id
        ] = message
        # ذخیره پیام بر اساس شناسه

        return message
        # بازگرداندن پیام ذخیره‌شده

    def get_by_id(self, message_id):
        # get_by_id = بازیابی پیام بر اساس شناسه

        return self._messages.get(
            message_id
        )
        # پیام یا None

    def get_all(self):
        # get_all = دریافت تمام پیام‌های Dead Letter

        return list(
            self._messages.values()
        )
        # تبدیل مقادیر به لیست