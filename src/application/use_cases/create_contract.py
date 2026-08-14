from application.commands.create_contract import CreateContractCommand
# CreateContractCommand = دستور ایجاد قرارداد

from domains.contracts.entities.contract import Contract
# Contract = موجودیت قرارداد

from domains.contracts.events.contract_created import ContractCreated
# ContractCreated = رویداد «قرارداد ایجاد شد»

from infrastructure.database.unit_of_work import UnitOfWork
# UnitOfWork = واحد کاری و مرز تراکنش


class CreateContractUseCase:
    # CreateContractUseCase = سناریوی کاربردی ایجاد قرارداد

    def __init__(
        self,
        dispatcher,
        contract_repository,
        unit_of_work: UnitOfWork,
    ):
        # dispatcher = توزیع‌کننده رویداد
        # contract_repository = مخزن قرارداد
        # unit_of_work = واحد کاری

        self.dispatcher = dispatcher
        # ذخیره توزیع‌کننده رویداد

        self.contract_repository = contract_repository
        # ذخیره مخزن قرارداد

        self.unit_of_work = unit_of_work
        # ذخیره واحد کاری

    def execute(
        self,
        command: CreateContractCommand,
    ):
        # execute = اجرای سناریوی ایجاد قرارداد
        # command = دستور ایجاد قرارداد

        def operation():
            # operation = عملیات ایجاد و ذخیره قرارداد

            contract = Contract(
                title=command.title,
                # title = عنوان قرارداد

                start_date=command.start_date,
                # start_date = تاریخ شروع

                end_date=command.end_date,
                # end_date = تاریخ پایان

                customer=command.customer_id,
                # customer_id = شناسه مشتری
            )

            contract.id = command.contract_id
            # contract_id = شناسه قرارداد

            self.contract_repository.save(
                contract
            )
            # save = ذخیره قرارداد

            return contract
            # بازگرداندن قرارداد ایجادشده

        contract = self.unit_of_work.run(
            operation
        )
        # run = اجرای عملیات در محدوده تراکنش
        # این متد ابتدا begin و سپس operation و در پایان commit را اجرا می‌کند
        # در صورت خطا نیز rollback انجام می‌شود

        event = ContractCreated(
            contract_id=contract.id
        )
        # ContractCreated = رویداد ایجاد قرارداد
        # contract_id = شناسه قرارداد

        self.dispatcher.dispatch(
            event
        )
        # dispatch = انتشار رویداد
        # این خط فقط بعد از موفقیت کامل UnitOfWork اجرا می‌شود

        return contract
        # return = بازگرداندن قرارداد ایجادشده