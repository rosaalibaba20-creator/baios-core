from application.commands.create_contract import CreateContractCommand
# CreateContractCommand = دستور ایجاد قرارداد

from domains.contracts.entities.contract import Contract
# Contract = موجودیت قرارداد

from domains.contracts.events.contract_created import ContractCreated
# ContractCreated = رویداد «قرارداد ایجاد شد»

from core.dispatcher.event_dispatcher import EventDispatcher
# EventDispatcher = توزیع‌کننده رویداد


class CreateContractHandler:
    # CreateContractHandler = پردازشگر دستور ایجاد قرارداد

    def __init__(self, dispatcher):
        # dispatcher = توزیع‌کننده رویداد تزریق‌شده

        self.dispatcher = dispatcher
        # ذخیره توزیع‌کننده برای استفاده هنگام ایجاد رویداد

    def handle(self, command):
        # handle = پردازش دستور
        # command = دستور ایجاد قرارداد

        contract = Contract(
            title=command.title,              # عنوان قرارداد
            start_date=command.start_date,    # تاریخ شروع
            end_date=command.end_date,        # تاریخ پایان
            customer=command.customer_id      # مشتری / شناسه مشتری
        )

        event = ContractCreated(
            contract_id=command.contract_id
            # contract_id = شناسه قرارداد
        )

        self.dispatcher.dispatch(event)
        # dispatch = ارسال رویداد به EventBus

        return contract
        # contract = قرارداد ایجادشده