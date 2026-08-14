from infrastructure.events.processed_event_repository import (
    InMemoryProcessedEventRepository,
)
# InMemoryProcessedEventRepository
# = مخزن Eventهای پردازش‌شده


def test_processed_event_repository_starts_empty():
    # = آزمون خالی بودن مخزن در ابتدا

    repository = (
        InMemoryProcessedEventRepository()
    )
    # ساخت Repository

    assert repository.exists(
        "EVT-1001"
    ) is False
    # Event جدید نباید قبلاً پردازش شده باشد

    assert repository.get_all() == set()
    # مخزن باید خالی باشد


def test_processed_event_repository_marks_event_as_processed():
    # = آزمون ثبت Event

    repository = (
        InMemoryProcessedEventRepository()
    )
    # ساخت Repository

    repository.mark_processed(
        "EVT-1002"
    )
    # ثبت Event

    assert repository.exists(
        "EVT-1002"
    ) is True
    # Event باید پردازش‌شده شناخته شود


def test_processed_event_repository_can_store_multiple_events():
    # = آزمون ذخیره چند Event

    repository = (
        InMemoryProcessedEventRepository()
    )
    # ساخت Repository

    repository.mark_processed(
        "EVT-1003"
    )
    # Event اول

    repository.mark_processed(
        "EVT-1004"
    )
    # Event دوم

    repository.mark_processed(
        "EVT-1005"
    )
    # Event سوم

    assert repository.exists(
        "EVT-1003"
    ) is True

    assert repository.exists(
        "EVT-1004"
    ) is True

    assert repository.exists(
        "EVT-1005"
    ) is True

    assert repository.get_all() == {
        "EVT-1003",
        "EVT-1004",
        "EVT-1005",
    }
    # بررسی کل Eventهای ثبت‌شده


def test_processed_event_repository_is_idempotent():
    # = آزمون اینکه ثبت دوباره Event نتیجه متفاوتی ایجاد نکند

    repository = (
        InMemoryProcessedEventRepository()
    )
    # ساخت Repository

    repository.mark_processed(
        "EVT-1006"
    )
    # ثبت اول

    repository.mark_processed(
        "EVT-1006"
    )
    # ثبت دوباره همان Event

    repository.mark_processed(
        "EVT-1006"
    )
    # ثبت بار سوم

    assert repository.get_all() == {
        "EVT-1006",
    }
    # فقط یک شناسه باید وجود داشته باشد