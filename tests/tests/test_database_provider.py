from bootstrap.database import DatabaseProvider
# DatabaseProvider = تأمین‌کننده مرکزی اجزای دیتابیس

from infrastructure.database.unit_of_work import UnitOfWork
# UnitOfWork = واحد کاری


def test_database_provider():
    # test_database_provider = آزمون تأمین‌کننده دیتابیس

    provider = DatabaseProvider(
        "postgresql://localhost/baios", backend="memory"
    )
    # provider = تأمین‌کننده دیتابیس

    unit_of_work = provider.get_unit_of_work()
    # unit_of_work = واحد کاری دریافت‌شده

    assert unit_of_work is not None
    # بررسی وجود واحد کاری

    assert isinstance(
        unit_of_work,
        UnitOfWork,
    )
    # بررسی نوع صحیح واحد کاری