CONTRACT_TABLE = "contracts"
# CONTRACT_TABLE = نام جدول قراردادها


CONTRACT_COLUMNS = {
    "id": "شناسه قرارداد",
    "customer_id": "شناسه مشتری",
    "title": "عنوان قرارداد",
    "start_date": "تاریخ شروع قرارداد",
    "end_date": "تاریخ پایان قرارداد",
    "created_at": "زمان ایجاد قرارداد",
    "updated_at": "زمان آخرین تغییر قرارداد",
}
# CONTRACT_COLUMNS = ستون‌های جدول قرارداد


def get_contract_columns():
    # get_contract_columns = دریافت ستون‌های جدول قرارداد

    return CONTRACT_COLUMNS.copy()
    # copy = ایجاد یک نسخه مستقل از تعریف ستون‌ها