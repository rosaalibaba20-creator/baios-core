from abc import ABC, abstractmethod
# ABC = کلاس پایه انتزاعی
# abstractmethod = متدی که باید توسط پیاده‌سازی مشخص شود

from domains.contracts.entities.contract import Contract
# Contract = موجودیت قرارداد


class ContractRepository(ABC):
    # ContractRepository = قرارداد انتزاعی مخزن قرارداد

    @abstractmethod
    def insert_if_absent(self, contract: Contract) -> bool:
        """Insert the contract exactly once and return whether it was inserted."""

    @abstractmethod
    def save(self, contract: Contract):
        # save = ذخیره قرارداد
        # contract = قرارداد موردنظر برای ذخیره

        pass

    @abstractmethod
    def get_by_id(self, contract_id):
        # get_by_id = دریافت قرارداد بر اساس شناسه
        # contract_id = شناسه قرارداد

        pass

    @abstractmethod
    def delete(self, contract_id):
        # delete = حذف قرارداد
        # contract_id = شناسه قرارداد

        pass
