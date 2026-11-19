from infrastructure.events.processed_event_repository import (
    InMemoryProcessedEventRepository,
    PostgresProcessedEventRepository,
)
from infrastructure.outbox.dead_letter_repository import InMemoryDeadLetterRepository
from infrastructure.outbox.outbox_repository import InMemoryOutboxRepository
from infrastructure.repositories.in_memory_contract_repository import (
    InMemoryContractRepository,
)
from infrastructure.repositories.postgres_contract_repository import (
    PostgresContractRepository,
)


class RepositoryProvider:
    def __init__(self, store=None, *, postgres_session=None):
        if postgres_session is None:
            self.contract_repository = InMemoryContractRepository(store)
            self.outbox_repository = InMemoryOutboxRepository(store)
            self.processed_event_repository = InMemoryProcessedEventRepository()
            self.dead_letter_repository = InMemoryDeadLetterRepository()
        else:
            from infrastructure.outbox.postgres_outbox_repository import (
                PostgresDeadLetterRepository,
                PostgresOutboxRepository,
            )

            self.contract_repository = PostgresContractRepository(postgres_session)
            self.outbox_repository = PostgresOutboxRepository(postgres_session)
            self.processed_event_repository = PostgresProcessedEventRepository(
                postgres_session
            )
            self.dead_letter_repository = PostgresDeadLetterRepository(
                self.outbox_repository
            )

    def get_contract_repository(self):
        return self.contract_repository
