from infrastructure.database.config import DatabaseConfig
# DatabaseConfig = تنظیمات دیتابیس

from infrastructure.database.connection import DatabaseConnection
# DatabaseConnection = اتصال دیتابیس

from infrastructure.database.session import DatabaseSession
# DatabaseSession = نشست دیتابیس

from infrastructure.database.transaction import TransactionManager
# TransactionManager = مدیر تراکنش


def test_transaction_manager():
    # test_transaction_manager = آزمون مدیریت تراکنش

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

    transaction = TransactionManager(
        session
    )
    # transaction = مدیر تراکنش

    assert transaction.is_active() is False
    # بررسی اینکه تراکنش در ابتدا فعال نیست

    transaction.begin()
    # begin = شروع تراکنش

    assert transaction.is_active() is True
    # بررسی فعال شدن تراکنش

    transaction.commit()
    # commit = ثبت نهایی تراکنش

    assert transaction.is_active() is False
    # بررسی پایان تراکنش