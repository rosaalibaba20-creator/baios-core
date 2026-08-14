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
# CreateContractHandler = پردازشگر دستور ایجاد قرارداد

from application.use_cases.create_contract import (
    CreateContractUseCase,
)
# CreateContractUseCase = سناریوی ایجاد قرارداد

from domains.contracts.events.contract_created import (
    ContractCreated,
)
# ContractCreated = رویداد ایجاد قرارداد

from domains.contracts.events.handlers import (
    handle_contract_created,
    send_contract_sms,
    send_contract_email,
)
# Handlerهای رویداد ContractCreated


class Container:
    # Container = محل مرکزی ساخت و اتصال وابستگی‌های BAIOS

    def __init__(
        self,
        database_url=None,
    ):
        # database_url = آدرس اختیاری دیتابیس

        # ==================================================
        # Database URL
        # ==================================================

        if database_url is None:
            database_url = (
                "postgresql://localhost/baios"
            )
        # URL پیش‌فرض برای محیط تست و توسعه


        # ==================================================
        # Event Bus
        # ==================================================

        self.bus = EventBus()
        # bus = گذرگاه مرکزی رویدادها

        self.event_bus = self.bus
        # event_bus = نام جایگزین برای سازگاری


        # ==================================================
        # Event Handlers
        # ==================================================

        self.bus.subscribe(
            ContractCreated,
            handle_contract_created,
        )
        # ثبت Handler اصلی قرارداد

        self.bus.subscribe(
            ContractCreated,
            send_contract_sms,
        )
        # ثبت Handler پیامک

        self.bus.subscribe(
            ContractCreated,
            send_contract_email,
        )
        # ثبت Handler ایمیل


        # ==================================================
        # Idempotency Repository
        # ==================================================

        self.processed_event_repository = (
            InMemoryProcessedEventRepository()
        )
        # processed_event_repository
        # = مخزن Eventهای پردازش‌شده


        # ==================================================
        # Event Dispatcher
        # ==================================================

        self.dispatcher = EventDispatcher(
            self.bus,
            self.processed_event_repository,
        )
        # dispatcher = توزیع‌کننده رویداد
        # Repository مربوط به Idempotency نیز
        # به Dispatcher تزریق می‌شود

        self.event_dispatcher = self.dispatcher
        # event_dispatcher = نام جایگزین


        # ==================================================
        # Outbox
        # ==================================================

        self.outbox_repository = (
            InMemoryOutboxRepository()
        )
        # outbox_repository = مخزن Outbox

        self.dead_letter_repository = (
            InMemoryDeadLetterRepository()
        )
        # dead_letter_repository = مخزن Dead Letter

        self.outbox_processor = OutboxProcessor(
            self.outbox_repository,
            self.dispatcher,
            self.dead_letter_repository,
        )
        # outbox_processor = پردازشگر Outbox


        # ==================================================
        # Repository Provider
        # ==================================================

        self.repository_provider = (
            RepositoryProvider()
        )
        # repository_provider = تأمین‌کننده Repositoryها

        self.contract_repository = (
            self.repository_provider
            .get_contract_repository()
        )
        # contract_repository = مخزن قرارداد


        # ==================================================
        # Database Provider
        # ==================================================

        self.database_provider = DatabaseProvider(
            database_url
        )
        # database_provider = تأمین‌کننده دیتابیس

        self.unit_of_work = (
            self.database_provider
            .get_unit_of_work()
        )
        # unit_of_work = واحد کاری دیتابیس


        # ==================================================
        # Create Contract Handler
        # ==================================================

        self.create_contract_handler = (
            CreateContractHandler(
                self.dispatcher
            )
        )
        # create_contract_handler
        # = پردازشگر دستور ایجاد قرارداد


        # ==================================================
        # Create Contract Use Case
        # ==================================================

        self.create_contract_use_case = (
            CreateContractUseCase(
                dispatcher=self.dispatcher,
                contract_repository=(
                    self.contract_repository
                ),
                unit_of_work=self.unit_of_work,
            )
        )
        # create_contract_use_case
        # = سناریوی کاربردی ایجاد قرارداد


    # ======================================================
    # Getters
    # ======================================================

    def get_event_bus(self):
        # get_event_bus = دریافت EventBus

        return self.bus


    def get_event_dispatcher(self):
        # get_event_dispatcher = دریافت Dispatcher

        return self.dispatcher


    def get_processed_event_repository(self):
        # get_processed_event_repository
        # = دریافت Repository مربوط به Idempotency

        return self.processed_event_repository


    def get_outbox_repository(self):
        # get_outbox_repository = دریافت OutboxRepository

        return self.outbox_repository


    def get_dead_letter_repository(self):
        # get_dead_letter_repository
        # = دریافت Dead Letter Repository

        return self.dead_letter_repository


    def get_outbox_processor(self):
        # get_outbox_processor = دریافت OutboxProcessor

        return self.outbox_processor


    def get_repository_provider(self):
        # get_repository_provider
        # = دریافت RepositoryProvider

        return self.repository_provider


    def get_contract_repository(self):
        # get_contract_repository
        # = دریافت Repository قرارداد

        return self.contract_repository


    def get_database_provider(self):
        # get_database_provider
        # = دریافت DatabaseProvider

        return self.database_provider


    def get_unit_of_work(self):
        # get_unit_of_work = دریافت UnitOfWork

        return self.unit_of_work


    def get_create_contract_handler(self):
        # get_create_contract_handler
        # = دریافت Handler ایجاد قرارداد

        return self.create_contract_handler


    def get_create_contract_use_case(self):
        # get_create_contract_use_case
        # = دریافت Use Case ایجاد قرارداد

        return self.create_contract_use_case