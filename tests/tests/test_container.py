from bootstrap.container import Container
# Container = محفظه مرکزی وابستگی‌های BAIOS

from domains.contracts.events.contract_created import ContractCreated
# ContractCreated = رویداد «قرارداد ایجاد شد»

from infrastructure.database.unit_of_work import UnitOfWork
# UnitOfWork = واحد کاری دیتابیس


def test_container():
    # test_container = آزمون ساخت Container

    container = Container(
        "postgresql://localhost/baios", backend="memory"
    )
    # container = محفظه مرکزی سیستم

    assert container.bus is not None
    # bus = گذرگاه رویداد

    assert container.dispatcher is not None
    # dispatcher = توزیع‌کننده رویداد

    assert container.repository_provider is not None
    # repository_provider = تأمین‌کننده Repository

    assert container.contract_repository is not None
    # contract_repository = مخزن قرارداد

    assert container.database_provider is not None
    # database_provider = تأمین‌کننده دیتابیس

    assert container.unit_of_work is not None
    # unit_of_work = واحد کاری دیتابیس

    assert isinstance(
        container.unit_of_work,
        UnitOfWork,
    )
    # بررسی نوع صحیح UnitOfWork

    assert container.create_contract_handler is not None
    # create_contract_handler = پردازشگر ایجاد قرارداد

    assert container.create_contract_use_case is not None
    # create_contract_use_case = سناریوی ایجاد قرارداد

    assert len(
        container.bus.handlers[ContractCreated]
    ) == 3
    # بررسی ثبت سه پردازشگر برای ContractCreated