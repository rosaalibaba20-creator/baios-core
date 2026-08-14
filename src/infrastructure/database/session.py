from infrastructure.database.connection import DatabaseConnection
# DatabaseConnection = مدیریت‌کننده اتصال دیتابیس


class DatabaseSession:
    # DatabaseSession = مدیریت‌کننده نشست دیتابیس

    def __init__(self, connection: DatabaseConnection):
        # connection = اتصال دیتابیس

        self.connection = connection
        # ذخیره اتصال

        self.active = False
        # active = وضعیت فعال بودن نشست

    def begin(self):
        # begin = شروع نشست

        if not self.connection.is_connected():
            # is_connected = بررسی اتصال دیتابیس

            raise RuntimeError(
                "Database connection is not active"
            )
            # RuntimeError = خطای اجرای عملیات

        self.active = True
        # فعال کردن نشست

    def commit(self):
        # commit = ثبت نهایی تغییرات

        if not self.active:
            # بررسی فعال بودن نشست

            raise RuntimeError(
                "Database session is not active"
            )

        self.active = False
        # پایان نشست پس از ثبت تغییرات

    def rollback(self):
        # rollback = لغو تغییرات

        if not self.active:
            # بررسی فعال بودن نشست

            raise RuntimeError(
                "Database session is not active"
            )

        self.active = False
        # پایان نشست پس از لغو تغییرات

    def is_active(self):
        # is_active = بررسی فعال بودن نشست

        return self.active
        # بازگرداندن وضعیت نشست