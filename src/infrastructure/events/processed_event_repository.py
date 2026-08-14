class InMemoryProcessedEventRepository:
    # InMemoryProcessedEventRepository
    # = مخزن رویدادهایی که قبلاً پردازش شده‌اند

    def __init__(self):
        # __init__ = سازنده مخزن

        self._processed_events = set()
        # _processed_events = مجموعه شناسه Eventهای پردازش‌شده

    def exists(self, event_id):
        # exists = بررسی اینکه Event قبلاً پردازش شده یا نه

        return event_id in self._processed_events
        # اگر شناسه وجود داشته باشد True برمی‌گرداند

    def mark_processed(self, event_id):
        # mark_processed = ثبت Event به‌عنوان پردازش‌شده

        self._processed_events.add(
            event_id
        )
        # اضافه کردن شناسه Event

    def get_all(self):
        # get_all = دریافت تمام Eventهای پردازش‌شده

        return set(
            self._processed_events
        )
        # بازگرداندن یک کپی از مجموعه