from domains.contracts.repositories.contract_repository import (
    ContractRepository,
)
# ContractRepository = قرارداد انتزاعی مخزن قرارداد

from infrastructure.database.mappers.contract_mapper import (
    ContractMapper,
)
# ContractMapper = نگاشت‌کننده بین Entity و Model


class InMemoryContractRepository(ContractRepository):
    # InMemoryContractRepository = مخزن موقت قراردادها در حافظه

    def __init__(self):
        # __init__ = سازنده مخزن

        self.contracts = {}
        # contracts = محل نگهداری مدل‌های قرارداد
        # {} = دیکشنری خالی

    def save(self, contract):
        # save = ذخیره قرارداد
        # contract = موجودیت قرارداد

        model = ContractMapper.to_model(
            contract
        )
        # model = مدل دیتابیس
        # to_model = تبدیل Entity به Model

        self.contracts[model.id] = model
        # ذخیره Model با شناسه قرارداد

    def get_by_id(self, contract_id):
        # get_by_id = دریافت قرارداد بر اساس شناسه
        # contract_id = شناسه قرارداد

        model = self.contracts.get(
            contract_id
        )
        # model = مدل ذخیره‌شده

        if model is None:
            # اگر قرارداد پیدا نشد

            return None
            # None = قرارداد وجود ندارد

        return ContractMapper.to_entity(
            model
        )
        # تبدیل Model به Entity قبل از تحویل به لایه بالاتر

    def delete(self, contract_id):
        # delete = حذف قرارداد
        # contract_id = شناسه قرارداد

        model = self.contracts.pop(
            contract_id,
            None,
        )
        # pop = حذف و بازگرداندن مدل
        # None = اگر قرارداد وجود نداشته باشد

        if model is None:
            # اگر قرارداد پیدا نشد

            return None

        return ContractMapper.to_entity(
            model
        )
        # بازگرداندن Entity قرارداد حذف‌شده