from core.event_bus.event_bus import EventBus
# EventBus = گذرگاه رویداد

from core.dispatcher.event_dispatcher import EventDispatcher
# EventDispatcher = توزیع‌کننده رویداد


class TestEvent:
    # TestEvent = رویداد آزمایشی

    pass


def event_handler(event):
    # event_handler = پردازشگر رویداد
    # event = رویداد دریافتی

    print("Handler executed")


def test_import():
    # test_import = آزمون اتصال EventBus و EventDispatcher

    bus = EventBus()
    # bus = گذرگاه رویداد

    bus.subscribe(
        TestEvent,
        event_handler,
    )
    # subscribe = ثبت پردازشگر برای رویداد

    dispatcher = EventDispatcher(
        bus
    )
    # dispatcher = توزیع‌کننده رویداد
    # bus = وابستگی تزریق‌شده

    dispatcher.dispatch(
        TestEvent()
    )
    # dispatch = ارسال رویداد
    # TestEvent() = ایجاد یک رویداد آزمایشی

    assert bus is not None
    # اطمینان از ساخته شدن گذرگاه