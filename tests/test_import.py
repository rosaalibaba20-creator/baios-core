from core.event_bus.event_bus import EventBus


class TestEvent:
    pass


def event_handler(event):
    print("Handler executed")


def test_import():

    bus = EventBus()

    bus.subscribe(TestEvent, event_handler)

    bus.publish(TestEvent())

    assert bus is not None