from domains.contracts.entities.contract import Contract
# Contract = موجودیت قرارداد در لایه دامنه

from infrastructure.database.models.contract_model import ContractModel
# ContractModel = مدل قرارداد در لایه دیتابیس


class ContractMapper:
    # ContractMapper = نگاشت‌کننده بین Entity و Database Model

    @staticmethod
    def to_model(contract: Contract):
        # to_model = تبدیل موجودیت دامنه به مدل دیتابیس
        # contract = موجودیت قرارداد

        return ContractModel(
            id=contract.id,
            # id = شناسه قرارداد

            customer_id=contract.customer,
            # customer_id = شناسه مشتری

            title=contract.title,
            # title = عنوان قرارداد

            start_date=contract.start_date,
            # start_date = تاریخ شروع

            end_date=contract.end_date,
            # end_date = تاریخ پایان

            created_at=contract.created_at,
            # created_at = زمان ایجاد

            updated_at=contract.updated_at,
            # updated_at = زمان آخرین تغییر
        )

    @staticmethod
    def to_entity(model: ContractModel):
        # to_entity = تبدیل مدل دیتابیس به موجودیت دامنه
        # model = مدل قرارداد دیتابیس

        contract = Contract(
            title=model.title,
            # title = عنوان قرارداد

            start_date=model.start_date,
            # start_date = تاریخ شروع

            end_date=model.end_date,
            # end_date = تاریخ پایان

            customer=model.customer_id,
            # customer = مشتری قرارداد
        )

        contract.id = model.id
        # id = شناسه قرارداد

        contract.created_at = model.created_at
        # created_at = زمان ایجاد

        contract.updated_at = model.updated_at
        # updated_at = زمان آخرین تغییر

        return contract
        # بازگرداندن موجودیت دامنه