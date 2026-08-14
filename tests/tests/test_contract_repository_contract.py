from infrastructure.repositories.in_memory_contract_repository import (
    InMemoryContractRepository,
)
# InMemoryContractRepository = مخزن موقت قراردادها

from domains.contracts.entities.contract import Contract
# Contract = موجودیت قرارداد


def repository_factory():
    # repository_factory = سازنده Repository برای تست

    return InMemoryContractRepository()
    # ایجاد Repository جدید


def test_repository_save_and_get_by_id():
    # test_repository_save_and_get_by_id
    # = آزمون ذخیره و بازیابی قرارداد

    repository = repository_factory()
    # repository = مخزن مورد آزمایش

    contract = Contract(
        title="Business Insurance",   # عنوان قرارداد
        start_date="2026-03-01",      # تاریخ شروع
        end_date="2027-03-01",        # تاریخ پایان
        customer="CU-003",            # مشتری قرارداد
    )

    contract.id = "C-4001"
    # id = شناسه قرارداد

    repository.save(
        contract
    )
    # save = ذخیره قرارداد

    result = repository.get_by_id(
        "C-4001"
    )
    # result = قرارداد بازیابی‌شده

    assert result is not None
    # بررسی وجود قرارداد

    assert result is not contract
    # Entity جدید باید ساخته شده باشد

    assert result.id == "C-4001"
    # بررسی شناسه

    assert result.title == "Business Insurance"
    # بررسی عنوان

    assert result.customer == "CU-003"
    # بررسی مشتری


def test_repository_returns_none_for_unknown_id():
    # test_repository_returns_none_for_unknown_id
    # = آزمون شناسه ناشناخته

    repository = repository_factory()
    # repository = مخزن مورد آزمایش

    result = repository.get_by_id(
        "UNKNOWN"
    )
    # UNKNOWN = شناسه‌ای که وجود ندارد

    assert result is None
    # انتظار داریم چیزی پیدا نشود


def test_repository_delete():
    # test_repository_delete = آزمون حذف قرارداد

    repository = repository_factory()
    # repository = مخزن مورد آزمایش

    contract = Contract(
        title="Life Insurance",       # عنوان قرارداد
        start_date="2026-04-01",      # تاریخ شروع
        end_date="2027-04-01",        # تاریخ پایان
        customer="CU-004",            # مشتری قرارداد
    )

    contract.id = "C-5001"
    # id = شناسه قرارداد

    repository.save(
        contract
    )
    # ذخیره قرارداد

    deleted_contract = repository.delete(
        "C-5001"
    )
    # delete = حذف قرارداد
    # deleted_contract = قرارداد حذف‌شده

    assert deleted_contract is not None
    # بررسی وجود قرارداد حذف‌شده

    assert deleted_contract is not contract
    # قرارداد برگشتی Entity جدید است

    assert deleted_contract.id == "C-5001"
    # بررسی شناسه

    assert deleted_contract.title == "Life Insurance"
    # بررسی عنوان

    result = repository.get_by_id(
        "C-5001"
    )
    # تلاش برای بازیابی قرارداد حذف‌شده

    assert result is None
    # قرارداد نباید دیگر وجود داشته باشد