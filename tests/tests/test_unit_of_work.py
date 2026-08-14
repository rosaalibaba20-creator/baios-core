from infrastructure.database.config import DatabaseConfig
# DatabaseConfig = تنظیمات دیتابیس

from infrastructure.database.connection import DatabaseConnection
# DatabaseConnection = اتصال دیتابیس

from infrastructure.database.session import DatabaseSession
# DatabaseSession = نشست دیتابیس

from infrastructure.database.transaction import TransactionManager
# TransactionManager = مدیر تراکنش

from infrastructure.database.unit_of_work import UnitOfWork
# UnitOfWork = واحد کاری


def test_unit_of_work():
    # test_unit_of_work = آزمون واحد کاری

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

    unit_of_work = UnitOfWork(
        transaction
    )
    # unit_of_work = واحد کاری

    assert unit_of_work.is_active() is False
    # بررسی غیرفعال بودن واحد کاری

    unit_of_work.begin()
    # begin = شروع واحد کاری

    assert unit_of_work.is_active() is True
    # بررسی فعال شدن واحد کاری

    unit_of_work.commit()
    # commit = ثبت نهایی

    assert unit_of_work.is_active() is False
    # بررسی پایان واحد کاری