from infrastructure.database.config import DatabaseConfig
# DatabaseConfig = تنظیمات پایگاه داده

from infrastructure.database.connection import DatabaseConnection
# DatabaseConnection = مدیریت‌کننده اتصال دیتابیس


def test_database_connection():
    # test_database_connection = آزمون اتصال پایگاه داده

    config = DatabaseConfig(
        "postgresql://localhost/baios"
    )
    # config = تنظیمات اتصال

    connection = DatabaseConnection(
        config
    )
    # connection = مدیریت‌کننده اتصال

    assert connection.is_connected() is False
    # is_connected = بررسی وضعیت اتصال
    # در ابتدا نباید متصل باشد

    connection.connect()
    # connect = برقراری اتصال

    assert connection.is_connected() is True
    # بررسی اتصال موفق

    connection.disconnect()
    # disconnect = قطع اتصال

    assert connection.is_connected() is False
    # بررسی قطع شدن اتصال