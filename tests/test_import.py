from core.event_bus.event_bus import EventBus


def test_import():

    bus = EventBus()

    assert bus is not None