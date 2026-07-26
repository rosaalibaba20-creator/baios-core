from core.event_bus.event_bus import EventBus
from core.dispatcher.event_dispatcher import EventDispatcher

class TestEvent:
    pass


def event_handler(event):
    print("Handler executed")


def test_import():

    dispatcher = EventDispatcher()

    dispatcher.bus.subscribe(TestEvent, event_handler)

    dispatcher.dispatch(TestEvent())

    assert dispatcher is not None