from infrastructure.database.schemas.contract_schema import (
    CONTRACT_TABLE,
    get_contract_columns,
)
# CONTRACT_TABLE = نام جدول قرارداد
# get_contract_columns = دریافت ستون‌های قرارداد


def test_contract_schema():
    # test_contract_schema = آزمون ساختار جدول قرارداد

    assert CONTRACT_TABLE == "contracts"
    # بررسی نام جدول

    columns = get_contract_columns()
    # columns = ستون‌های جدول

    assert "id" in columns
    # id = شناسه قرارداد

    assert "customer_id" in columns
    # customer_id = شناسه مشتری

    assert "title" in columns
    # title = عنوان قرارداد

    assert "start_date" in columns
    # start_date = تاریخ شروع

    assert "end_date" in columns
    # end_date = تاریخ پایان

    assert "created_at" in columns
    # created_at = زمان ایجاد

    assert "updated_at" in columns
    # updated_at = زمان آخرین تغییر