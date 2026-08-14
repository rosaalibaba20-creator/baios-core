from bootstrap.container import Container
# Container = محفظه مرکزی وابستگی‌ها


def test_container_creates_processed_event_repository():
    # = آزمون ساخت Repository مربوط به Idempotency

    container = Container()
    # ساخت Container

    repository = (
        container.get_processed_event_repository()
    )
    # دریافت Repository

    assert repository is not None
    # Repository باید وجود داشته باشد


def test_container_connects_repository_to_dispatcher():
    # = آزمون اتصال Repository به Dispatcher

    container = Container()
    # ساخت Container

    repository = (
        container.get_processed_event_repository()
    )
    # دریافت Repository

    dispatcher = (
        container.get_event_dispatcher()
    )
    # دریافت Dispatcher

    assert (
        dispatcher.processed_event_repository
        is repository
    )
    # هر دو باید دقیقاً یک نمونه باشند


def test_container_uses_same_idempotency_repository():
    # = آزمون Singleton بودن Repository در محدوده Container

    container = Container()
    # ساخت Container

    repository_1 = (
        container.get_processed_event_repository()
    )
    # دریافت اول

    repository_2 = (
        container.get_processed_event_repository()
    )
    # دریافت دوم

    assert repository_1 is repository_2
    # باید همان شیء باشد


def test_container_connects_outbox_processor_to_dispatcher():
    # = آزمون اتصال OutboxProcessor به Dispatcher

    container = Container()
    # ساخت Container

    processor = (
        container.get_outbox_processor()
    )
    # دریافت Processor

    dispatcher = (
        container.get_event_dispatcher()
    )
    # دریافت Dispatcher

    assert processor.dispatcher is dispatcher
    # Processor و Dispatcher باید به هم متصل باشند


def test_container_connects_outbox_processor_to_dead_letter_repository():
    # = آزمون اتصال Dead Letter Repository

    container = Container()
    # ساخت Container

    processor = (
        container.get_outbox_processor()
    )
    # دریافت Processor

    repository = (
        container.get_dead_letter_repository()
    )
    # دریافت Dead Letter Repository

    assert (
        processor.dead_letter_repository
        is repository
    )
    # باید همان نمونه باشد