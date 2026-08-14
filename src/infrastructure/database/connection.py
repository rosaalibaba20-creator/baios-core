from infrastructure.database.config import DatabaseConfig
# DatabaseConfig = تنظیمات پایگاه داده


class DatabaseConnection:
    # DatabaseConnection = مدیریت‌کننده اتصال پایگاه داده

    def __init__(self, config: DatabaseConfig):
        # config = تنظیمات اتصال دیتابیس

        self.config = config
        # ذخیره تنظیمات دیتابیس

        self.connected = False
        # connected = وضعیت اتصال
        # False = هنوز متصل نشده‌ایم

    def connect(self):
        # connect = برقراری اتصال به دیتابیس

        if not self.config.is_configured():
            # is_configured = بررسی وجود تنظیمات اتصال

            raise ValueError(
                "Database configuration is missing"
            )
            # ValueError = خطای تنظیمات نامعتبر

        self.connected = True
        # ثبت وضعیت اتصال

    def disconnect(self):
        # disconnect = قطع اتصال دیتابیس

        self.connected = False
        # تغییر وضعیت به «قطع‌شده»

    def is_connected(self):
        # is_connected = بررسی وضعیت اتصال

        return self.connected
        # بازگرداندن وضعیت اتصال