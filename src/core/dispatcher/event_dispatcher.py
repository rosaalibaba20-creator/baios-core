from core.event_bus.event_bus import EventBus


class EventDispatcher:

    def __init__(self):

        self.bus = EventBus()

    def dispatch(self, event):

        print(
            f"Dispatching {type(event).__name__}"
        )

        self.bus.publish(event)