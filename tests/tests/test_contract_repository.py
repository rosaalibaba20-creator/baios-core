from infrastructure.repositories.in_memory_contract_repository import (
    InMemoryContractRepository,
)
# InMemoryContractRepository = مخزن موقت قراردادها

from domains.contracts.entities.contract import Contract
# Contract = موجودیت قرارداد


def test_contract_repository_save_and_get():
    # test_contract_repository_save_and_get
    # = آزمون ذخیره و بازیابی قرارداد

    repository = InMemoryContractRepository()
    # repository = مخزن قرارداد

    contract = Contract(
        title="Car Insurance",       # عنوان قرارداد
        start_date="2026-01-01",     # تاریخ شروع
        end_date="2027-01-01",       # تاریخ پایان
        customer="CU-001",           # مشتری قرارداد
    )

    contract.id = "C-3001"
    # id = شناسه قرارداد

    repository.save(
        contract
    )
    # save = ذخیره قرارداد

    stored_contract = repository.get_by_id(
        "C-3001"
    )
    # stored_contract = قرارداد بازیابی‌شده
    # get_by_id = بازیابی بر اساس شناسه

    assert stored_contract is not None
    # بررسی وجود قرارداد

    assert stored_contract is not contract
    # بررسی اینکه Repository یک Object جدید از Entity برمی‌گرداند

    assert stored_contract.id == contract.id
    # بررسی شناسه

    assert stored_contract.title == contract.title
    # بررسی عنوان

    assert stored_contract.customer == contract.customer
    # بررسی مشتری

    assert stored_contract.start_date == contract.start_date
    # بررسی تاریخ شروع

    assert stored_contract.end_date == contract.end_date
    # بررسی تاریخ پایان