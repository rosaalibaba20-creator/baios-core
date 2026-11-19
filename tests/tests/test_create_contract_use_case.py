import pytest

from bootstrap.container import Container
# Container = محل مرکزی ساخت و اتصال وابستگی‌های BAIOS

from application.commands.create_contract import CreateContractCommand
# CreateContractCommand = دستور ایجاد قرارداد
from application.use_cases.create_contract import ContractCreationConflict
from domains.contracts.events.contract_created import ContractCreated


def test_create_contract_use_case():
    # test_create_contract_use_case = آزمون کامل سناریوی ایجاد قرارداد

    command = CreateContractCommand(
        contract_id="C-2001",       # شناسه قرارداد
        customer_id="CU-002",       # شناسه مشتری
        title="Home Insurance",     # عنوان قرارداد
        start_date="2026-02-01",    # تاریخ شروع
        end_date="2027-02-01",      # تاریخ پایان
    )

    container = Container()
    # container = محل مرکزی ساخت وابستگی‌ها

    use_case = container.create_contract_use_case
    # use_case = سناریوی کاربردی ایجاد قرارداد

    contract = use_case.execute(
        command
    )
    # execute = اجرای سناریو
    # command = دستور ایجاد قرارداد
    # contract = قرارداد ایجادشده

    assert contract is not None
    # بررسی ایجاد موفق قرارداد

    assert contract.id == "C-2001"
    # بررسی شناسه قرارداد

    assert contract.title == "Home Insurance"
    # بررسی عنوان قرارداد

    assert contract.customer == "CU-002"
    # بررسی مشتری قرارداد

    assert contract.start_date == "2026-02-01"
    # بررسی تاریخ شروع

    assert contract.end_date == "2027-02-01"
    # بررسی تاریخ پایان

    stored_contract = container.contract_repository.get_by_id(
        "C-2001"
    )
    # stored_contract = قرارداد ذخیره‌شده
    # get_by_id = بازیابی قرارداد بر اساس شناسه

    assert stored_contract is not None
    # بررسی وجود قرارداد در Repository

    assert stored_contract is not contract
    # Repository باید Entity جداگانه‌ای برگرداند

    assert stored_contract.id == contract.id
    # بررسی شناسه قرارداد

    assert stored_contract.title == contract.title
    # بررسی عنوان قرارداد

    assert stored_contract.customer == contract.customer
    # بررسی مشتری قرارداد

    assert stored_contract.start_date == contract.start_date
    # بررسی تاریخ شروع

    assert stored_contract.end_date == contract.end_date
    # بررسی تاریخ پایان


def test_create_contract_replay_in_memory_dispatches_once():
    container = Container(backend="memory")
    events = []
    container.bus.subscribe(ContractCreated, events.append)
    command = CreateContractCommand(
        "C-MEM-IDEMPOTENT", "CU-002", "Home Insurance", "2026-02-01", "2027-02-01"
    )

    handler = container.get_create_contract_handler()
    original = handler.handle(command)
    replay = handler.handle(command)
    assert replay.id == original.id
    assert replay.created_at == original.created_at
    assert replay.updated_at == original.updated_at

    command.title = "Different contract"
    with pytest.raises(ContractCreationConflict, match="different details"):
        handler.handle(command)

    assert [event.contract_id for event in events] == [original.id]
    assert container.contract_repository.get_by_id(original.id).title == original.title
