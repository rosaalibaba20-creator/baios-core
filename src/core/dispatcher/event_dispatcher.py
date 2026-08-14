class EventDispatcher:
    # EventDispatcher = توزیع‌کننده رویداد

    def __init__(
        self,
        bus,
        processed_event_repository=None,
    ):
        # bus = گذرگاه رویداد
        # processed_event_repository
        # = مخزن Eventهای پردازش‌شده

        self.bus = bus
        # ذخیره EventBus

        self.processed_event_repository = (
            processed_event_repository
        )
        # ذخیره Repository مربوط به Idempotency

    def dispatch(self, event):
        # dispatch = ارسال رویداد
        # event = رویدادی که باید ارسال شود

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
            # اگر Repository مربوط به Idempotency
            # فعال باشد و Event شناسه داشته باشد

            if self.processed_event_repository.exists(
                event_id
            ):
                # بررسی اینکه Event قبلاً پردازش شده است

                return False
                # Event قبلاً پردازش شده است

        self.bus.publish(
            event
        )
        # publish = انتشار Event در EventBus

        if (
            self.processed_event_repository
            is not None
            and event_id is not None
        ):
            # بعد از انتشار موفق Event

            self.processed_event_repository.mark_processed(
                event_id
            )
            # ثبت Event به‌عنوان پردازش‌شده

        return True
        # True = Event جدید بود و Dispatch شد
        # False = Event قبلاً پردازش شده بود