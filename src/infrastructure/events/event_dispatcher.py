class EventDispatcher:
    # EventDispatcher = توزیع‌کننده رویدادها

    def __init__(
        self,
        bus,
        processed_event_repository=None,
    ):
        # bus = EventBus
        # processed_event_repository
        # = مخزن Eventهای پردازش‌شده

        self.bus = bus
        # ذخیره EventBus

        self.processed_event_repository = (
            processed_event_repository
        )
        # ذخیره مخزن Idempotency

    def dispatch(self, event):
        # dispatch = ارسال Event

        event_id = getattr(
            event,
            "event_id",
            None,
        )
        # event_id = شناسه Event

        if (
            self.processed_event_repository
            is not None
            and event_id is not None
        ):
            # اگر مخزن Idempotency فعال باشد
            # و Event شناسه داشته باشد

            if self.processed_event_repository.exists(
                event_id
            ):
                # بررسی پردازش قبلی

                return False
                # Event قبلاً پردازش شده است
                # بنابراین Handler دوباره اجرا نمی‌شود

        self.bus.dispatch(
            event
        )
        # ارسال Event به EventBus

        if (
            self.processed_event_repository
            is not None
            and event_id is not None
        ):
            # بعد از اجرای موفق Event

            self.processed_event_repository.mark_processed(
                event_id
            )
            # ثبت Event به‌عنوان پردازش‌شده

        return True
        # True = Event جدید بود و Dispatch شد
        # False = Event قبلاً پردازش شده بود