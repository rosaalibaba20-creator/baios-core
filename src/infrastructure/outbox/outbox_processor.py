class OutboxProcessor:
    # OutboxProcessor = پردازشگر صندوق خروجی

    def __init__(
        self,
        repository,
        dispatcher,
        dead_letter_repository=None,
    ):
        # repository = مخزن Outbox
        # dispatcher = توزیع‌کننده Event
        # dead_letter_repository = مخزن Dead Letter

        self.repository = repository
        # ذخیره مخزن Outbox

        self.dispatcher = dispatcher
        # ذخیره Dispatcher

        self.dead_letter_repository = (
            dead_letter_repository
        )
        # ذخیره مخزن Dead Letter

    def process_pending(self):
        # process_pending = پردازش پیام‌های در انتظار

        messages = self.repository.get_unprocessed()
        # دریافت پیام‌های پردازش‌نشده

        processed_count = 0
        # processed_count = تعداد پیام‌های موفق

        for message in messages:
            # message = پیام فعلی

            if not message.can_retry():
                # اگر پیام دیگر امکان Retry ندارد

                continue
                # از پردازش آن عبور می‌کنیم

            message.record_attempt()
            # ثبت یک تلاش

            try:
                event = self._build_event(
                    message
                )
                # تبدیل پیام به Event

                self.dispatcher.dispatch(
                    event
                )
                # ارسال Event

                message.mark_as_processed()
                # علامت‌گذاری پردازش موفق

                self.repository.save(
                    message
                )
                # ذخیره وضعیت جدید

                processed_count += 1
                # افزایش تعداد موفقیت‌ها

            except Exception as error:
                # error = خطای رخ‌داده

                message.record_failure(
                    error
                )
                # ثبت خطا

                self.repository.save(
                    message
                )
                # ذخیره وضعیت پیام

                if (
                    message.is_dead_letter()
                    and self.dead_letter_repository
                    is not None
                ):
                    # اگر پیام به Dead Letter رسیده باشد

                    self.dead_letter_repository.save(
                        message
                    )
                    # انتقال پیام به Dead Letter Repository

        return processed_count
        # بازگرداندن تعداد پیام‌های موفق

    def _build_event(self, message):
        # _build_event = تبدیل OutboxMessage به Event

        if message.event_type == "ContractCreated":
            # بررسی نوع رویداد

            from domains.contracts.events.contract_created import (
                ContractCreated,
            )
            # ContractCreated = رویداد ایجاد قرارداد

            return ContractCreated(
                contract_id=message.payload[
                    "contract_id"
                ]
            )
            # ساخت Event

        raise ValueError(
            f"Unknown event type: {message.event_type}"
        )
        # نوع Event ناشناخته