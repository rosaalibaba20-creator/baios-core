import logging


logger = logging.getLogger(__name__)


class EventBus:

    def __init__(self):
        self.handlers = {}

    def subscribe(self, event_type, handler):

        if event_type not in self.handlers:
            self.handlers[event_type] = []

        self.handlers[event_type].append(handler)
        logger.debug("Subscribed %s to %s", handler.__name__, event_type.__name__)

    def publish(self, event):

        event_type = type(event)

        if event_type in self.handlers:

            for handler in self.handlers[event_type]:
                handler(event)
