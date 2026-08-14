from infrastructure.repositories.in_memory_contract_repository import (
    InMemoryContractRepository,
)
# InMemoryContractRepository = مخزن موقت قراردادها در حافظه


class RepositoryProvider:
    # RepositoryProvider = تأمین‌کننده مرکزی Repositoryها

    def __init__(self):
        # __init__ = سازنده تأمین‌کننده

        self.contract_repository = (
            InMemoryContractRepository()
        )
        # contract_repository = مخزن قرارداد
        # InMemoryContractRepository = پیاده‌سازی فعلی در حافظه

    def get_contract_repository(self):
        # get_contract_repository = دریافت مخزن قرارداد

        return self.contract_repository
        # return = بازگرداندن Repository