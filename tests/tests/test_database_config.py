from infrastructure.database.config import DatabaseConfig
# DatabaseConfig = تنظیمات پایگاه داده


def test_database_config():
    # test_database_config = آزمون تنظیمات دیتابیس

    config = DatabaseConfig(
        "postgresql://localhost/baios"
    )
    # config = تنظیمات دیتابیس
    # database_url = نشانی اتصال آزمایشی

    assert config.database_url == (
        "postgresql://localhost/baios"
    )
    # بررسی صحیح بودن نشانی دیتابیس

    assert config.is_configured() is True
    # is_configured = بررسی آماده بودن تنظیمات