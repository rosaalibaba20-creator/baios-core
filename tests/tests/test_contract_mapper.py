from datetime import datetime
# datetime = تاریخ و زمان

from domains.contracts.entities.contract import Contract
# Contract = موجودیت قرارداد

from infrastructure.database.models.contract_model import ContractModel
# ContractModel = مدل دیتابیس قرارداد

from infrastructure.database.mappers.contract_mapper import (
    ContractMapper,
)
# ContractMapper = نگاشت‌کننده قرارداد


def test_contract_entity_to_model():
    # test_contract_entity_to_model
    # = آزمون تبدیل Entity به Model

    now = datetime.now()
    # now = زمان فعلی

    contract = Contract(
        title="Car Insurance",       # عنوان قرارداد
        start_date="2026-07-01",     # تاریخ شروع
        end_date="2027-07-01",       # تاریخ پایان
        customer="CU-007",           # مشتری قرارداد
    )

    contract.id = "C-7001"
    # id = شناسه قرارداد

    contract.created_at = now
    # created_at = زمان ایجاد

    contract.updated_at = now
    # updated_at = زمان آخرین تغییر

    model = ContractMapper.to_model(
        contract
    )
    # to_model = تبدیل Entity به Model

    assert isinstance(
        model,
        ContractModel,
    )
    # بررسی نوع Model

    assert model.id == "C-7001"
    # بررسی شناسه

    assert model.customer_id == "CU-007"
    # بررسی مشتری

    assert model.title == "Car Insurance"
    # بررسی عنوان


def test_contract_model_to_entity():
    # test_contract_model_to_entity
    # = آزمون تبدیل Model به Entity

    now = datetime.now()
    # now = زمان فعلی

    model = ContractModel(
        id="C-8001",
        # شناسه قرارداد

        customer_id="CU-008",
        # شناسه مشتری

        title="Life Insurance",
        # عنوان قرارداد

        start_date="2026-08-01",
        # تاریخ شروع

        end_date="2027-08-01",
        # تاریخ پایان

        created_at=now,
        # زمان ایجاد

        updated_at=now,
        # زمان آخرین تغییر
    )

    contract = ContractMapper.to_entity(
        model
    )
    # to_entity = تبدیل Model به Entity

    assert isinstance(
        contract,
        Contract,
    )
    # بررسی نوع Entity

    assert contract.id == "C-8001"
    # بررسی شناسه

    assert contract.customer == "CU-008"
    # بررسی مشتری

    assert contract.title == "Life Insurance"
    # بررسی عنوان

    assert contract.created_at == now
    # بررسی زمان ایجاد

    assert contract.updated_at == now
    # بررسی زمان آخرین تغییر