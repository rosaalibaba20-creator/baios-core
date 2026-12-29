from infrastructure.events.event_dispatcher import (
    EventDispatcher,
)
# EventDispatcher = توزیع‌کننده Event

from infrastructure.events.processed_event_repository import (
    InMemoryProcessedEventRepository,
)
# Repository = مخزن Eventهای پردازش‌شده


class FakeEvent:
    # FakeEvent = Event آزمایشی

    def __init__(
        self,
        event_id,
    ):
        # event_id = شناسه Event

        self.event_id = event_id
        # ذخیره شناسه Event


class SpyBus:
    # SpyBus = EventBus آزمایشی

    def __init__(self):
        # __init__ = سازنده

        self.events = []
        # events = Eventهای دریافت‌شده

    def dispatch(
        self,
        event,
    ):
        # dispatch = دریافت Event

        self.events.append(
            event
        )
        # ثبت Event


def test_dispatcher_dispatches_new_event():
    # = آزمون ارسال Event جدید

    bus = SpyBus()
    # ساخت Bus آزمایشی

    repository = (
        InMemoryProcessedEventRepository()
    )
    # ساخت Repository

    dispatcher = EventDispatcher(
        bus,
        repository,
    )
    # ساخت Dispatcher

    event = FakeEvent(
        "EVT-2001"
    )
    # ساخت Event

    result = dispatcher.dispatch(
        event
    )
    # ارسال Event

    assert result is True
    # Event جدید باید Dispatch شود

    assert len(
        bus.events
    ) == 1
    # دقیقاً یک Event باید ارسال شده باشد

    assert repository.exists(
        "EVT-2001"
    ) is True
    # Event باید ثبت شده باشد


def test_dispatcher_skips_duplicate_event():
    # = آزمون جلوگیری از اجرای دوباره Event

    bus = SpyBus()
    # Bus آزمایشی

    repository = (
        InMemoryProcessedEventRepository()
    )
    # Repository

    dispatcher = EventDispatcher(
        bus,
        repository,
    )
    # Dispatcher

    event = FakeEvent(
        "EVT-2002"
    )
    # Event

    first_result = dispatcher.dispatch(
        event
    )
    # اجرای اول

    second_result = dispatcher.dispatch(
        event
    )
    # اجرای دوم

    assert first_result is True
    # اجرای اول باید موفق باشد

    assert second_result is False
    # اجرای دوم باید Skip شود

    assert len(
        bus.events
    ) == 1
    # Bus فقط یک بار باید Event دریافت کرده باشد

    assert repository.exists(
        "EVT-2002"
    ) is True
    # Event در Repository ثبت شده است


def test_dispatcher_skips_event_already_in_repository():
    # = آزمون Eventی که قبلاً در Repository ثبت شده است

    bus = SpyBus()
    # Bus

    repository = (
        InMemoryProcessedEventRepository()
    )
    # Repository

    repository.mark_processed(
        "EVT-2003"
    )
    # Event قبلاً پردازش شده است

    dispatcher = EventDispatcher(
        bus,
        repository,
    )
    # Dispatcher

    event = FakeEvent(
        "EVT-2003"
    )
    # Event تکراری

    result = dispatcher.dispatch(
        event
    )
    # تلاش برای Dispatch

    assert result is False
    # باید Skip شود

    assert len(
        bus.events
    ) == 0
    # هیچ Handler نباید اجرا شود


def test_dispatcher_without_idempotency_repository_still_dispatches():
    # = آزمون سازگاری با نسخه قدیمی Dispatcher

    bus = SpyBus()
    # Bus

    dispatcher = EventDispatcher(
        bus
    )
    # Dispatcher بدون Repository

    event = FakeEvent(
        "EVT-2004"
    )
    # Event

    result = dispatcher.dispatch(
        event
    )
    # ارسال Event

    assert result is True
    # باید ارسال شود

    assert len(
        bus.events
    ) == 1
    # یک Event باید دریافت شده باشد

def test_contract_retry_after_partial_delivery_preserves_each_synthetic_effect_once():
    from uuid import uuid4

    import pytest

    from bootstrap.container import Container
    from domains.contracts.events.contract_created import ContractCreated
    from domains.contracts.events.handlers import (
        handled_contract_ids, sent_email_contract_ids, sent_sms_contract_ids,
    )

    core = Container(backend="memory")
    contract_id = str(uuid4())
    event = ContractCreated(contract_id, event_id=str(uuid4()))
    attempts = []

    def fail_once(message):
        attempts.append(message.event_id)
        if len(attempts) == 1:
            raise RuntimeError("synthetic interruption")

    core.bus.handlers[ContractCreated].insert(2, fail_once)
    with pytest.raises(RuntimeError, match="synthetic interruption"):
        core.dispatcher.dispatch(event)
    assert not core.processed_event_repository.exists(event.event_id)
    assert contract_id not in sent_email_contract_ids
    assert core.dispatcher.dispatch(ContractCreated(contract_id, event_id=event.event_id))
    assert core.dispatcher.dispatch(event) is False
    assert attempts == [event.event_id] * 2
    for effects in (handled_contract_ids, sent_sms_contract_ids, sent_email_contract_ids):
        assert effects.count(contract_id) == 1
