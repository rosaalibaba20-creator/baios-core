class UnitOfWork:
    # UnitOfWork = واحد کاری و مرز مدیریت تراکنش

    def __init__(self, transaction):
        # __init__ = سازنده واحد کاری
        # transaction = مدیر تراکنش

        self.transaction = transaction
        # transaction = ذخیره مدیر تراکنش

        self._active = False
        # _active = وضعیت فعال بودن تراکنش

    def is_active(self):
        # is_active = بررسی فعال بودن تراکنش

        return self._active
        # برگرداندن وضعیت فعلی تراکنش

    def begin(self):
        # begin = شروع تراکنش

        self.transaction.begin()
        # شروع تراکنش توسط مدیر تراکنش

        self._active = True
        # ثبت وضعیت فعال تراکنش

    def commit(self):
        # commit = ثبت نهایی تراکنش

        self.transaction.commit()
        # ثبت نهایی تغییرات

        self._active = False
        # تراکنش دیگر فعال نیست

    def rollback(self):
        # rollback = لغو تراکنش

        self.transaction.rollback()
        # لغو تغییرات تراکنش

        self._active = False
        # تراکنش دیگر فعال نیست

    def run(self, operation):
        # run = اجرای یک عملیات در محدوده یک تراکنش
        # operation = عملیاتی که باید داخل تراکنش اجرا شود

        self.begin()
        # begin = شروع تراکنش

        try:
            result = operation()
            # result = نتیجه اجرای عملیات

            self.commit()
            # commit = ثبت نهایی تراکنش

            return result
            # بازگرداندن نتیجه عملیات موفق

        except Exception:
            # Exception = هر خطایی که هنگام اجرای عملیات رخ دهد

            self.rollback()
            # rollback = لغو تراکنش

            raise
            # raise = ارسال دوباره همان خطا به لایه بالاتر