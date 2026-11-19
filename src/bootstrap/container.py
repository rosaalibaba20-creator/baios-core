from core.event_bus.event_bus import EventBus
# EventBus = گذرگاه مرکزی رویداد


from core.dispatcher.event_dispatcher import EventDispatcher
# EventDispatcher = توزیع‌کننده رویداد


from infrastructure.events.processed_event_repository import (
    InMemoryProcessedEventRepository,
)
# ProcessedEventRepository = مخزن Eventهای پردازش‌شده


from infrastructure.outbox.outbox_repository import (
    InMemoryOutboxRepository,
)
# OutboxRepository = مخزن پیام‌های Outbox


from infrastructure.outbox.dead_letter_repository import (
    InMemoryDeadLetterRepository,
)
# DeadLetterRepository = مخزن پیام‌های شکست‌خورده


from infrastructure.outbox.outbox_processor import (
    OutboxProcessor,
)
# OutboxProcessor = پردازشگر Outbox


from bootstrap.repositories import (
    RepositoryProvider,
)
# RepositoryProvider = تأمین‌کننده Repositoryها


from bootstrap.database import (
    DatabaseProvider,
)
# DatabaseProvider = تأمین‌کننده دیتابیس


from application.handlers.create_contract import (
    CreateContractHandler,
)
# CreateContractHandler = پردازشگر Command


from application.use_cases.create_contract import (
    CreateContractUseCase,
)
# CreateContractUseCase = سناریوی کاربردی ایجاد قرارداد


from domains.contracts.events.contract_created import (
    ContractCreated,
)
# ContractCreated = رویداد ایجاد قرارداد


from domains.contracts.events.handlers import (
    handle_contract_created,
    send_contract_sms,
    send_contract_email,
)
# Event Handlers



class Container:
    # Container = محل مرکزی ساخت و اتصال وابستگی‌های BAIOS


    def __init__(
        self,
        database_url=None,
    ):

        if database_url is None:
            database_url = (
                "postgresql://localhost/baios"
            )


        # ==============================
        # Event Bus
        # ==============================

        self.bus = EventBus()

        self.event_bus = self.bus


        # ==============================
        # Event Handlers
        # ==============================

        self.bus.subscribe(
            ContractCreated,
            handle_contract_created,
        )

        self.bus.subscribe(
            ContractCreated,
            send_contract_sms,
        )

        self.bus.subscribe(
            ContractCreated,
            send_contract_email,
        )


        # ==============================
        # Idempotency
        # ==============================

        self.processed_event_repository = (
            InMemoryProcessedEventRepository()
        )


        # ==============================
        # Dispatcher
        # ==============================

        self.dispatcher = EventDispatcher(
            self.bus,
            self.processed_event_repository,
        )

        self.event_dispatcher = self.dispatcher



        # ==============================
        # Database Provider
        # ==============================

        self.database_provider = DatabaseProvider(
            database_url
        )


        self.unit_of_work = (
            self.database_provider
            .get_unit_of_work()
        )



        # ==============================
        # Outbox
        # ==============================

        self.outbox_repository = (
            InMemoryOutboxRepository(self.database_provider.session.store)
        )

        self.dead_letter_repository = (
            InMemoryDeadLetterRepository()
        )


        self.outbox_processor = OutboxProcessor(
            self.outbox_repository,
            self.dispatcher,
            self.dead_letter_repository,
        )



        # ==============================
        # Repository Provider
        # ==============================

        self.repository_provider = (
            RepositoryProvider(self.database_provider.session.store)
        )


        self.contract_repository = (
            self.repository_provider
            .get_contract_repository()
        )



        # ==============================
        # Create Contract UseCase
        # ==============================

        self.create_contract_use_case = (
            CreateContractUseCase(
                contract_repository=(
                    self.contract_repository
                ),
                unit_of_work=self.unit_of_work,
                outbox_repository=self.outbox_repository,
                process_outbox_message=self.outbox_processor.process_message,
            )
        )


        # ==============================
        # Create Contract Handler
        # ==============================

        self.create_contract_handler = (
            CreateContractHandler(
                self.create_contract_use_case
            )
        )



    # ==============================
    # Getters
    # ==============================


    def get_event_bus(self):
        return self.bus


    def get_event_dispatcher(self):
        return self.dispatcher


    def get_processed_event_repository(self):
        return self.processed_event_repository


    def get_outbox_repository(self):
        return self.outbox_repository


    def get_dead_letter_repository(self):
        return self.dead_letter_repository


    def get_outbox_processor(self):
        return self.outbox_processor


    def get_repository_provider(self):
        return self.repository_provider


    def get_contract_repository(self):
        return self.contract_repository


    def get_database_provider(self):
        return self.database_provider


    def get_unit_of_work(self):
        return self.unit_of_work


    def get_create_contract_handler(self):
        return self.create_contract_handler


    def get_create_contract_use_case(self):
        return self.create_contract_use_case