from application.handlers.create_contract import CreateContractHandler
from application.use_cases.create_contract import CreateContractUseCase
from application.use_cases.customer_club import CustomerClub
from application.use_cases.get_contract import GetContractUseCase
from application.use_cases.insurance_renewals import InsuranceRenewals
from bootstrap.database import DatabaseProvider
from bootstrap.repositories import RepositoryProvider
from core.ai_gateway import AIGateway
from core.dispatcher.event_dispatcher import EventDispatcher
from core.event_bus.event_bus import EventBus
from domains.contracts.events.contract_created import ContractCreated
from domains.contracts.events.handlers import (
    handle_contract_created,
    send_contract_email,
    send_contract_sms,
)
from infrastructure.outbox.outbox_processor import OutboxProcessor


class Container:
    def __init__(self, database_url=None, *, backend=None, ai_gateway=None):
        self.database_provider = DatabaseProvider(database_url, backend=backend)
        self.unit_of_work = self.database_provider.get_unit_of_work()
        session = self.database_provider.session
        uses_postgres = self.database_provider.backend == "postgresql"
        if uses_postgres:
            self.repository_provider = RepositoryProvider(postgres_session=session)
        else:
            self.repository_provider = RepositoryProvider(session.store)

        self.bus = self.event_bus = EventBus()
        self.bus.subscribe(ContractCreated, handle_contract_created)
        self.bus.subscribe(ContractCreated, send_contract_sms)
        self.bus.subscribe(ContractCreated, send_contract_email)

        self.processed_event_repository = self.repository_provider.processed_event_repository
        self.dispatcher = self.event_dispatcher = EventDispatcher(
            self.bus, self.processed_event_repository
        )
        self.contract_repository = self.repository_provider.get_contract_repository()
        self.outbox_repository = self.repository_provider.outbox_repository
        self.dead_letter_repository = self.repository_provider.dead_letter_repository
        self.customer_club = CustomerClub(
            self.repository_provider.customer_club_repository, self.unit_of_work, self.outbox_repository,
        )
        self.insurance_renewals = InsuranceRenewals(
            self.repository_provider.insurance_policy_repository,
            self.unit_of_work,
            self.outbox_repository,
        )

        self.outbox_processor = OutboxProcessor(
            self.outbox_repository,
            self.dispatcher,
            # در PostgreSQL وضعیت Dead Letter در خود ردیف Outbox ذخیره می‌شود.
            dead_letter_repository=None if uses_postgres else self.dead_letter_repository,
            unit_of_work=self.unit_of_work if uses_postgres else None,
        )
        self.create_contract_use_case = CreateContractUseCase(
            self.contract_repository,
            self.unit_of_work,
            self.outbox_repository,
            process_outbox_message=None if uses_postgres else self.outbox_processor.process_message,
        )
        self.create_contract_handler = CreateContractHandler(self.create_contract_use_case)
        self.get_contract_use_case = GetContractUseCase(self.contract_repository)
        if ai_gateway is not None:
            # Custom gateways preserve their explicit caller-supplied policy.
            self.ai_gateway = ai_gateway
        elif uses_postgres:
            from application.ai_call_budget import DurableAICallGuard
            from infrastructure.budget_ledger_postgres import PostgresBudgetLedger
            from infrastructure.database.postgres import PostgresSession

            ledger = PostgresBudgetLedger(PostgresSession(self.database_provider.connection))
            # Default policy remains live_model_enabled=False; no model is wired.
            self.ai_gateway = AIGateway(model_call_guard=DurableAICallGuard(ledger))
        else:
            self.ai_gateway = AIGateway()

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

    def get_ai_gateway(self):
        return self.ai_gateway
