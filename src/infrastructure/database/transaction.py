from infrastructure.database.session import DatabaseSession
# DatabaseSession = نشست دیتابیس


class TransactionManager:
    # TransactionManager = مدیر تراکنش‌های دیتابیس

    def __init__(self, session: DatabaseSession):
        # session = نشست دیتابیس

        self.session = session
        # ذخیره نشست دیتابیس

    def begin(self):
        # begin = شروع تراکنش

        self.session.begin()
        # شروع نشست برای اجرای تراکنش

    def commit(self):
        # commit = ثبت نهایی تراکنش

        self.session.commit()
        # ثبت تغییرات

    def rollback(self):
        # rollback = لغو تراکنش

        self.session.rollback()
        # لغو تغییرات

    def is_active(self):
        # is_active = بررسی فعال بودن تراکنش

        return self.session.is_active()
        # بازگرداندن وضعیت تراکنش