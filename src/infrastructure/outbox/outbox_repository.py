from infrastructure.database.memory_store import InMemoryStore


class InMemoryOutboxRepository:
    def __init__(self, store=None):
        self.store = store if store is not None else InMemoryStore()

    def save(self, message):
        with self.store.table("outbox") as messages:
            messages[message.message_id] = message
        return message

    def get_by_id(self, message_id):
        with self.store.table("outbox") as messages:
            return messages.get(message_id)

    def get_unprocessed(self):
        with self.store.table("outbox") as messages:
            return [message for message in messages.values() if not message.is_processed()]
