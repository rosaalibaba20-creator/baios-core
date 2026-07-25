class EventDispatcher:

    def dispatch(self, event):

        print(
            f"Dispatching {type(event).__name__}"
        )