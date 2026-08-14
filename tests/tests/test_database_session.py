from infrastructure.database.config import DatabaseConfig
# DatabaseConfig = تنظیمات دیتابیس

from infrastructure.database.connection import DatabaseConnection
# DatabaseConnection = اتصال دیتابیس

from infrastructure.database.session import DatabaseSession
# DatabaseSession = نشست دیتابیس


def test_database_session():
    # test_database_session = آزمون نشست دیتابیس

    config = DatabaseConfig(
        "postgresql://localhost/baios"
    )
    # config = تنظیمات اتصال

    connection = DatabaseConnection(
        config
    )
    # connection = اتصال دیتابیس

    connection.connect()
    # connect = برقراری اتصال

    session = DatabaseSession(
        connection
    )
    # session = نشست دیتابیس

    assert session.is_active() is False
    # is_active = بررسی فعال بودن نشست

    session.begin()
    # begin = شروع نشست

    assert session.is_active() is True
    # بررسی فعال شدن نشست

    session.commit()
    # commit = ثبت نهایی تغییرات

    assert session.is_active() is False
    # بررسی پایان نشست