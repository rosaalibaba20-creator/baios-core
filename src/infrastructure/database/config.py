import os
# os = ابزار دسترسی به تنظیمات محیط سیستم


class DatabaseConfig:
    # DatabaseConfig = تنظیمات اتصال پایگاه داده

    def __init__(
        self,
        database_url=None,
    ):
        # database_url = نشانی اتصال به پایگاه داده

        self.database_url = (
            database_url
            or os.getenv(
                "BAIOS_DATABASE_URL"
            )
        )
        # BAIOS_DATABASE_URL = متغیر محیطی نشانی دیتابیس

    def is_configured(self):
        # is_configured = بررسی اینکه تنظیمات دیتابیس وجود دارد یا نه

        return bool(
            self.database_url
        )
        # bool = تبدیل مقدار به درست/نادرست