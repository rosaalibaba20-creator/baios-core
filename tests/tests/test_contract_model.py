from datetime import datetime
# datetime = تاریخ و زمان

from infrastructure.database.models.contract_model import (
    ContractModel,
)
# ContractModel = مدل قرارداد دیتابیس


def test_contract_model():
    # test_contract_model = آزمون مدل دیتابیس قرارداد

    now = datetime.now()
    # now = زمان فعلی

    model = ContractModel(
        id="C-6001",                 # شناسه قرارداد
        customer_id="CU-006",        # شناسه مشتری
        title="Home Insurance",      # عنوان قرارداد
        start_date="2026-06-01",     # تاریخ شروع
        end_date="2027-06-01",       # تاریخ پایان
        created_at=now,              # زمان ایجاد
        updated_at=now,              # زمان آخرین تغییر
    )

    assert model.id == "C-6001"
    # بررسی شناسه قرارداد

    assert model.customer_id == "CU-006"
    # بررسی شناسه مشتری

    assert model.title == "Home Insurance"
    # بررسی عنوان

    assert model.start_date == "2026-06-01"
    # بررسی تاریخ شروع

    assert model.end_date == "2027-06-01"
    # بررسی تاریخ پایان

    assert model.created_at == now
    # بررسی زمان ایجاد

    assert model.updated_at == now
    # بررسی زمان آخرین تغییر