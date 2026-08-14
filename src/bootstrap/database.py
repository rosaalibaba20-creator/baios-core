from infrastructure.database.config import DatabaseConfig
# DatabaseConfig = تنظیمات پایگاه داده

from infrastructure.database.connection import DatabaseConnection
# DatabaseConnection = اتصال پایگاه داده

from infrastructure.database.session import DatabaseSession
# DatabaseSession = نشست پایگاه داده

from infrastructure.database.transaction import TransactionManager
# TransactionManager = مدیر تراکنش

from infrastructure.database.unit_of_work import UnitOfWork
# UnitOfWork = واحد کاری


class DatabaseProvider:
    # DatabaseProvider = تأمین‌کننده مرکزی اجزای دیتابیس

    def __init__(self, database_url=None):
        # database_url = نشانی اتصال پایگاه داده

        self.config = DatabaseConfig(
            database_url
        )
        # config = تنظیمات دیتابیس

        self.connection = DatabaseConnection(
            self.config
        )
        # connection = اتصال دیتابیس

        self.connection.connect()
        # connect = برقراری اتصال
        # در اینجا اتصال توسط Composition Root آماده می‌شود

        self.session = DatabaseSession(
            self.connection
        )
        # session = نشست دیتابیس

        self.transaction = TransactionManager(
            self.session
        )
        # transaction = مدیر تراکنش

        self.unit_of_work = UnitOfWork(
            self.transaction
        )
        # unit_of_work = واحد کاری

    def get_unit_of_work(self):
        # get_unit_of_work = دریافت واحد کاری

        return self.unit_of_work
        # بازگرداندن واحد کاری