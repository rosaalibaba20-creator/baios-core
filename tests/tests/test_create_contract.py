from application.commands.create_contract import CreateContractCommand
# CreateContractCommand = دستور ایجاد قرارداد

from bootstrap.container import Container
# Container = محفظه مرکزی وابستگی‌های سیستم

from domains.contracts.events.handlers import (
    handled_contract_ids,
    sent_sms_contract_ids,
    sent_email_contract_ids,
)
# handled_contract_ids = قراردادهای پردازش‌شده
# sent_sms_contract_ids = قراردادهای دارای پیامک
# sent_email_contract_ids = قراردادهای دارای ایمیل


def test_create_contract_command():
    # test_create_contract_command = آزمون کامل ایجاد قرارداد

    command = CreateContractCommand(
        contract_id="C-1001",       # شناسه قرارداد
        customer_id="CU-001",       # شناسه مشتری
        title="Car Insurance",      # عنوان قرارداد
        start_date="2026-01-01",    # تاریخ شروع
        end_date="2027-01-01",      # تاریخ پایان
    )

    container = Container()
    # container = محفظه مرکزی وابستگی‌های BAIOS

    handler = container.create_contract_handler
    # handler = پردازشگر دستور ایجاد قرارداد
    # این وابستگی توسط Container ساخته شده است

    contract = handler.handle(
        command
    )
    # handle = پردازش دستور
    # command = دستور ایجاد قرارداد
    # contract = قرارداد ایجادشده

    assert contract.title == "Car Insurance"
    # بررسی عنوان قرارداد

    assert contract.customer == "CU-001"
    # بررسی مشتری قرارداد

    assert "C-1001" in handled_contract_ids
    # بررسی پردازش رویداد

    assert "C-1001" in sent_sms_contract_ids
    # بررسی ارسال پیامک

    assert "C-1001" in sent_email_contract_ids
    # بررسی ارسال ایمیل