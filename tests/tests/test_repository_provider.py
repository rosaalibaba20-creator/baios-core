from bootstrap.repositories import RepositoryProvider
# RepositoryProvider = تأمین‌کننده مرکزی Repositoryها

from infrastructure.repositories.in_memory_contract_repository import (
    InMemoryContractRepository,
)
# InMemoryContractRepository = مخزن موقت قراردادها


def test_repository_provider():
    # test_repository_provider = آزمون تأمین‌کننده Repository

    provider = RepositoryProvider()
    # provider = تأمین‌کننده Repositoryها

    repository = provider.get_contract_repository()
    # repository = مخزن قرارداد دریافت‌شده

    assert repository is not None
    # بررسی وجود Repository

    assert isinstance(
        repository,
        InMemoryContractRepository,
    )
    # بررسی اینکه فعلاً پیاده‌سازی حافظه‌ای استفاده می‌شود